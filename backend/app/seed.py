"""启动种子：评审账号 + 公开岗位 + 演示模拟岗位。"""
import json
from datetime import date, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from .config import settings
from .models import DataSnapshot, Job, Profile, User
from .security import hash_password

DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "public_jobs_raw.json"
DEMO_FILE = Path(__file__).resolve().parents[1] / "data" / "demo_jobs.json"


def seed_review_user(db: Session) -> User:
    user = db.query(User).filter(User.username == settings.review_username).first()
    if user:
        return user
    user = User(
        username=settings.review_username,
        password_hash=hash_password(settings.review_password),
        display_name="评审账号",
    )
    db.add(user)
    db.flush()
    db.add(
        Profile(
            user_id=user.id,
            name="林晓",
            gender="女",
            birth_date="2004-05",
            education="本科",
            degree="学士",
            school="上海大学",
            major="市场营销",
            graduation_month="2026-06",
            is_fresh_graduate=True,
            political_status="群众",
            hometown="浙江杭州",
            language_level="CET-6",
            target_cities=["上海", "杭州"],
            expected_industry="互联网 / 消费",
        )
    )
    db.commit()
    return user


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _import_payload(
    db: Session,
    payload: dict,
    *,
    mode: str | None,
    operator: str,
    coverage_note: str | None,
    source_label: str | None = None,
) -> int:
    meta = payload.get("meta", {})
    items = payload.get("jobs", [])

    collected_at = None
    try:
        collected_at = datetime.fromisoformat(meta.get("collected_at", "")).replace(tzinfo=None)
    except ValueError:
        collected_at = None

    pages = meta.get("pages")
    if isinstance(pages, list):
        source_pages = [p.get("page") if isinstance(p, dict) else p for p in pages]
    else:
        source_pages = [source_label] if source_label else []

    snapshot = DataSnapshot(
        collected_at=collected_at or datetime.utcnow(),
        mode=mode or meta.get("mode", "import"),
        source_pages=source_pages,
        total_jobs=len(items),
        coverage_note=coverage_note or meta.get("coverage_note", ""),
        operator=operator,
    )
    db.add(snapshot)
    db.flush()

    today = date.today()
    for item in items:
        deadline = _parse_date(item.get("deadline"))
        job = Job(
            source_job_id=item["source_job_id"],
            snapshot_id=snapshot.id,
            title=item.get("title", "未命名岗位"),
            company=item.get("company"),
            company_nature=item.get("company_nature"),
            location=item.get("location"),
            education=item.get("education"),
            major_requirement=item.get("major_requirement"),
            recruit_type=item.get("recruit_type"),
            deadline=deadline,
            deadline_kind=item.get("deadline_kind"),
            salary=item.get("salary"),
            source_url=item.get("source_url") or "",
            source_policy_class=item.get("source_policy_class"),
            publish_date=_parse_date(item.get("publish_date")),
            collected_at=collected_at or datetime.utcnow(),
            is_expired=bool(deadline and deadline < today),
            raw_json=item,
        )
        db.add(job)
    db.commit()
    return len(items)


def import_public_jobs(db: Session) -> int:
    if db.query(Job).count() > 0 or not DATA_FILE.exists():
        return 0
    payload = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    return _import_payload(db, payload, mode=None, operator="collect_public.py", coverage_note=None)


def import_demo_jobs(db: Session) -> int:
    """导入明确标注的演示模拟数据（可重复启动，幂等）。"""
    if not DEMO_FILE.exists():
        return 0
    if db.query(Job).filter(Job.source_job_id.like("demo-%")).count() > 0:
        return 0
    payload = json.loads(DEMO_FILE.read_text(encoding="utf-8"))
    return _import_payload(
        db,
        payload,
        mode="synthetic-demo",
        operator="seed.py",
        coverage_note="演示用模拟岗位数据（非职点迷津真实数据），界面已标注「演示数据」。",
        source_label="demo_jobs.json",
    )


def init_seed(db: Session) -> None:
    seed_review_user(db)
    import_public_jobs(db)
    import_demo_jobs(db)
