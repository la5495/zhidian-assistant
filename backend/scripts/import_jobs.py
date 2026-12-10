"""通用岗位数据导入：JSON / CSV / Excel -> SQLite（或 MySQL）。

用法示例：
    # 预览，不写库
    python backend/scripts/import_jobs.py --source 新岗位数据.xlsx --dry-run

    # 导入到线上同一个 SQLite
    python backend/scripts/import_jobs.py --source 新岗位数据.xlsx \
        --database-url sqlite:///./app.db \
        --mode evaluator-provided \
        --coverage-note "评测方提供，2026-12-10 导入"

字段会自动做中英文映射（岗位名称/公司/学历/专业/截止时间等），
按 source_job_id 去重：已存在则更新，不存在则新增；每次导入生成一条采集快照。
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

ALIASES = {
    "source_job_id": ["source_job_id", "job_id", "岗位id", "岗位编号", "职位id", "id"],
    "title": ["title", "岗位名称", "职位名称", "岗位", "职位", "标题", "招聘岗位"],
    "company": ["company", "公司", "单位", "招聘单位", "企业", "企业名称", "公司名称"],
    "company_nature": ["company_nature", "单位性质", "企业性质", "公司性质"],
    "location": ["location", "工作地点", "城市", "地点", "工作城市"],
    "education": ["education", "学历", "学历要求"],
    "major_requirement": ["major_requirement", "专业", "专业要求", "专业类别"],
    "recruit_type": ["recruit_type", "招聘类型", "招聘对象", "招聘方式"],
    "graduation_year": ["graduation_year", "毕业年份", "届别"],
    "political_status": ["political_status", "政治面貌"],
    "age_limit": ["age_limit", "年龄", "年龄要求"],
    "language_req": ["language_req", "外语", "外语要求", "英语要求"],
    "work_experience": ["work_experience", "工作经验", "经验要求"],
    "deadline": ["deadline", "截止时间", "报名截止时间", "截止日期", "报名截止"],
    "deadline_kind": ["deadline_kind", "截止类型"],
    "salary": ["salary", "薪资", "薪酬", "工资"],
    "description": ["description", "岗位职责", "职位描述", "岗位要求", "岗位描述", "任职要求"],
    "source_url": ["source_url", "原始链接", "链接", "详情链接", "url"],
    "source_policy_class": ["source_policy_class", "来源类型"],
    "publish_date": ["publish_date", "发布日期", "发布时间"],
}


def normalize_key(key) -> str:
    return str(key).strip().lower().replace(" ", "").replace("_", "").replace("-", "")


def load_rows(path: Path) -> list[dict]:
    suffix = path.suffix.lower()
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in ("jobs", "data", "items", "list", "rows"):
                if isinstance(data.get(key), list):
                    return data[key]
            return [data]
        raise ValueError("JSON 顶层既不是数组也不是对象")
    if suffix in (".csv", ".tsv"):
        delimiter = "\t" if suffix == ".tsv" else ","
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f, delimiter=delimiter))
    if suffix in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook

        wb = load_workbook(path, read_only=True, data_only=True)
        ws = wb.active
        rows = ws.iter_rows(values_only=True)
        headers = [str(h).strip() if h is not None else "" for h in next(rows)]
        result = []
        for row in rows:
            if not any(v is not None and str(v).strip() for v in row):
                continue
            result.append(dict(zip(headers, row)))
        wb.close()
        return result
    raise ValueError(f"不支持的文件类型：{suffix}（支持 .json/.csv/.xlsx）")


def to_date(value) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text or any(k in text for k in ("无固定", "长期", "不限")):
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y年%m月%d日", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    m = re.search(r"(20\d{2})\D+(\d{1,2})\D+(\d{1,2})", text)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    return None


def jsonable(row: dict) -> dict:
    return {
        str(k): (v.isoformat() if isinstance(v, (date, datetime)) else v)
        for k, v in row.items()
    }


def map_row(raw: dict, collected_at: datetime) -> dict | None:
    index = {normalize_key(k): v for k, v in raw.items()}
    row: dict = {}
    for field, aliases in ALIASES.items():
        for alias in aliases:
            value = index.get(normalize_key(alias))
            if value not in (None, ""):
                row[field] = str(value).strip() if isinstance(value, str) else value
                break

    if not row.get("title"):
        return None

    if not row.get("source_job_id"):
        basis = "|".join(str(row.get(k, "")) for k in ("title", "company", "location", "deadline", "source_url"))
        row["source_job_id"] = "gen-" + hashlib.sha1(basis.encode("utf-8")).hexdigest()[:16]
    else:
        row["source_job_id"] = str(row["source_job_id"]).strip()

    if not row.get("source_url"):
        sid = row["source_job_id"]
        row["source_url"] = (
            f"https://www.zhidianmijin.com.cn/jobs/{sid}" if re.fullmatch(r"[0-9a-f-]{36}", sid) else ""
        )

    row["deadline"] = to_date(row.get("deadline"))
    row["publish_date"] = to_date(row.get("publish_date"))
    if not row.get("deadline_kind"):
        row["deadline_kind"] = "exact" if row.get("deadline") else "open_ended"
    row["collected_at"] = collected_at
    return row


def main() -> None:
    parser = argparse.ArgumentParser(description="导入岗位数据到数据库")
    parser.add_argument("--source", required=True, help="json / csv / xlsx 文件路径")
    parser.add_argument("--database-url", default="", help="覆盖 DATABASE_URL（默认读取环境变量）")
    parser.add_argument("--mode", default="import", help="采集模式，如 import / evaluator-provided")
    parser.add_argument("--coverage-note", default="", help="覆盖范围说明")
    parser.add_argument("--collected-at", default="", help="采集时间（ISO），默认当前时间")
    parser.add_argument("--dry-run", action="store_true", help="只预览，不写数据库")
    args = parser.parse_args()

    source = Path(args.source)
    if not source.exists():
        print(f"文件不存在：{source}", file=sys.stderr)
        sys.exit(1)

    collected_at = (
        datetime.fromisoformat(args.collected_at)
        if args.collected_at
        else datetime.now()
    ).replace(tzinfo=None)

    raw_rows = load_rows(source)
    pairs: list[tuple[dict, dict]] = []
    for raw in raw_rows:
        row = map_row(raw, collected_at)
        if row:
            pairs.append((raw, row))
    mapped = [row for _, row in pairs]
    skipped = len(raw_rows) - len(mapped)
    print(f"读取 {len(raw_rows)} 行，可导入 {len(mapped)} 行，跳过 {skipped} 行（缺岗位名称）")

    if args.dry_run:
        for row in mapped[:3]:
            print(json.dumps({k: str(v) for k, v in row.items() if v not in (None, "")}, ensure_ascii=False, indent=2))
        print("dry-run 完成，未写数据库。")
        return

    if args.database_url:
        os.environ["DATABASE_URL"] = args.database_url

    from app.database import Base, SessionLocal, engine
    from app.models import DataSnapshot, Job

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    inserted = updated = 0
    try:
        snapshot = DataSnapshot(
            collected_at=collected_at,
            mode=args.mode,
            source_pages=[str(source)],
            total_jobs=len(mapped),
            coverage_note=args.coverage_note or f"导入自 {source.name}",
            operator="import_jobs.py",
        )
        db.add(snapshot)
        db.flush()

        today = date.today()
        for raw, row in pairs:
            is_expired = bool(row.get("deadline") and row["deadline"] < today)
            existing = db.query(Job).filter(Job.source_job_id == row["source_job_id"]).first()
            if existing:
                for key, value in row.items():
                    if value not in (None, "") or key in ("deadline", "publish_date", "collected_at"):
                        setattr(existing, key, value)
                existing.snapshot_id = snapshot.id
                existing.is_expired = is_expired
                existing.raw_json = jsonable(raw)
                updated += 1
            else:
                job = Job(
                    **row,
                    snapshot_id=snapshot.id,
                    is_expired=is_expired,
                    raw_json=jsonable(raw),
                )
                db.add(job)
                db.flush()  # 让同批次重复 ID 能被后续查询命中
                inserted += 1
        db.commit()
    finally:
        db.close()

    print(f"导入完成：新增 {inserted} 条，更新 {updated} 条，快照 ID {snapshot.id}")


if __name__ == "__main__":
    main()
