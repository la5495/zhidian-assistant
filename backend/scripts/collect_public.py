"""采集职点迷津「未登录公开可见」的岗位数据（合规版）。

数据来源：仅访问 robots.txt 允许的公开页面 `/` 与 `/jobs`。
说明：站点共 4444 页（约 8.8 万岗位），第 2 页起与详情页需要登录；
      本脚本不绕过任何登录验证，只采集公开首页可见的岗位。

用法：
    python backend/scripts/collect_public.py

输出：
    backend/data/public_jobs_raw.json   岗位数据 + 采集元信息
"""
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

BASE = "https://www.zhidianmijin.com.cn"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
}
# 只采集公开页面（robots 允许），不触碰 /api 等禁止路径
PUBLIC_PAGES = [("/", "首页精选"), ("/jobs", "岗位列表首屏")]

ROOT = Path(__file__).resolve().parents[1]          # backend/
OUT_FILE = ROOT / "data" / "public_jobs_raw.json"

OBJECT_START = re.compile(r'\{id:"([0-9a-f-]{36})"')
STRING_FIELD = re.compile(r'(\w+):"((?:[^"\\]|\\.)*)"')
NUMBER_FIELD = re.compile(r"(\w+):(-?\d+(?:\.\d+)?)")
BOOL_FIELD = re.compile(r"(\w+):(true|false|null)")

# 数据里字段名 → 我们的统一字段名
FIELD_MAP = {
    "id": "source_job_id",
    "title": "title",
    "companyName": "company",
    "companyNature": "company_nature",
    "city": "location",
    "degree": "education",
    "majorRequirement": "major_requirement",
    "positionType": "recruit_type",
    "deadline": "deadline",
    "deadlineKind": "deadline_kind",
    "salary": "salary",
    "sourcePolicyClass": "source_policy_class",
    "publishDate": "publish_date",
}


def _decode(raw: str) -> str:
    """还原 JS 字符串转义。"""
    try:
        return json.loads(f'"{raw}"')
    except json.JSONDecodeError:
        return raw


def _object_chunks(html: str):
    """按花括号配对（跳过字符串）截取完整的 JS 对象字面量。"""
    for match in OBJECT_START.finditer(html):
        start = match.start()
        depth, i, in_str, esc = 0, start, False, False
        while i < len(html):
            ch = html[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            elif ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    yield html[start : i + 1]
                    break
            i += 1


# 只有具备岗位特征的字段才算岗位对象（排除公告/公司等其他类型）
JOB_FIELDS = ("city", "companyName", "degree", "deadline", "majorRequirement", "positionType")


def extract_jobs(html: str) -> list[dict]:
    """从 SSR 页面内嵌的 RSC 数据中提取岗位对象。"""
    jobs: list[dict] = []
    for chunk in _object_chunks(html):
        job_id_match = OBJECT_START.search(chunk)
        if not job_id_match:
            continue
        job_id = job_id_match.group(1)

        raw: dict[str, object] = {}
        for key, val in STRING_FIELD.findall(chunk):
            raw[key] = _decode(val)
        for key, val in NUMBER_FIELD.findall(chunk):
            raw.setdefault(key, float(val) if "." in val else int(val))
        for key, val in BOOL_FIELD.findall(chunk):
            raw.setdefault(key, {"true": True, "false": False, "null": None}[val])

        if not any(k in raw for k in JOB_FIELDS):
            continue  # 不是岗位对象

        job = {
            FIELD_MAP[k]: v
            for k, v in raw.items()
            if k in FIELD_MAP and v not in (None, "")
        }
        if job.get("source_job_id") and job.get("title"):
            job["source_url"] = f"{BASE}/jobs/{job_id}"
            jobs.append(job)
    return jobs


def merge_jobs(groups: list[list[dict]]) -> list[dict]:
    """按 source_job_id 去重，保留字段更完整的一条。"""
    merged: dict[str, dict] = {}
    for jobs in groups:
        for job in jobs:
            key = job["source_job_id"]
            if key not in merged or len(job) > len(merged[key]):
                merged[key] = job
    return sorted(merged.values(), key=lambda j: j.get("publish_date", ""), reverse=True)


def main() -> None:
    session = requests.Session()
    session.headers.update(HEADERS)

    all_groups: list[list[dict]] = []
    page_stats: list[dict] = []
    for path, label in PUBLIC_PAGES:
        print(f"抓取 {label}: {BASE}{path} ...")
        resp = session.get(BASE + path, timeout=30)
        resp.raise_for_status()
        jobs = extract_jobs(resp.text)
        all_groups.append(jobs)
        page_stats.append({"page": path, "label": label, "job_count": len(jobs)})
        print(f"  -> {len(jobs)} 个岗位对象")
        time.sleep(1.5)  # 限速，避免给目标站点造成压力

    jobs = merge_jobs(all_groups)
    collected_at = datetime.now().astimezone().isoformat(timespec="seconds")

    payload = {
        "meta": {
            "source": BASE,
            "collected_at": collected_at,
            "mode": "public-unauthenticated",
            "pages": page_stats,
            "total_unique_jobs": len(jobs),
            "coverage_note": (
                "仅采集未登录公开可见页面（/ 与 /jobs 首屏）。"
                "站点岗位总量约 4444 页 × 20 条；第 2 页起及岗位详情需登录，"
                "本数据未包含完整详情字段。"
            ),
        },
        "jobs": jobs,
    }

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n完成：{len(jobs)} 个唯一岗位 -> {OUT_FILE}")
    print("采集时间:", collected_at)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        print("采集失败:", type(exc).__name__, exc, file=sys.stderr)
        sys.exit(1)
