"""岗位列表、详情、匹配与数据覆盖信息。"""
import hashlib
import json
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, get_optional_user
from ..models import DataSnapshot, Job, MatchResult, Profile, User
from ..services.matching import (
    VERDICT_ORDER,
    match_job,
    profile_to_dict,
    summarize,
)
from ..services.serializers import job_to_dict, job_with_match
from .profile import get_or_create_profile

router = APIRouter(prefix="/api", tags=["jobs"])

SITE_TOTAL_PAGES = 4444


def _profile_hash(profile: Profile) -> str:
    raw = json.dumps(profile_to_dict(profile), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _latest_snapshot(db: Session) -> DataSnapshot | None:
    return db.query(DataSnapshot).order_by(DataSnapshot.id.desc()).first()


def _coverage_meta(db: Session) -> dict:
    total = db.query(Job).count()
    demo = db.query(Job).filter(Job.source_policy_class == "demo").count()
    real = total - demo

    snapshot = (
        db.query(DataSnapshot)
        .filter(DataSnapshot.mode == "public-unauthenticated")
        .order_by(DataSnapshot.id.desc())
        .first()
    ) or _latest_snapshot(db)
    if not snapshot:
        return {}
    collected = snapshot.collected_at.strftime("%Y-%m-%d") if snapshot.collected_at else "未知时间"
    return {
        "collected_at": snapshot.collected_at.isoformat() if snapshot.collected_at else None,
        "mode": snapshot.mode,
        "total_unique_jobs": total,
        "real_jobs": real,
        "demo_jobs": demo,
        "site_total_pages": SITE_TOTAL_PAGES,
        "coverage_note": (
            f"真实公开岗位 {real} 条（{collected} 采集，未登录公开页）"
            f" + 演示模拟岗位 {demo} 条（界面已标注，非真实数据）。"
            "站点总量约 4444 页 × 20；第 2 页起与详情需登录。"
        ),
    }


@router.get("/jobs")
def list_jobs(
    q: str | None = None,
    verdict: str | None = None,
    city: str | None = None,
    education: str | None = None,
    recruit_type: str | None = None,
    sort: str = "latest",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    query = db.query(Job)
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Job.title.ilike(like), Job.company.ilike(like), Job.major_requirement.ilike(like)))
    if city:
        query = query.filter(Job.location.ilike(f"%{city}%"))
    if education:
        query = query.filter(Job.education.ilike(f"%{education}%"))
    if recruit_type:
        query = query.filter(Job.recruit_type.ilike(f"%{recruit_type}%"))

    jobs = query.all()
    profile = get_or_create_profile(db, user) if user else None

    items = []
    for job in jobs:
        match = match_job(profile, job) if profile else None
        if verdict and match and match["verdict"] != verdict.upper():
            continue
        items.append((job, match))

    if sort == "deadline":
        items.sort(key=lambda x: (x[0].deadline is None, x[0].deadline or date.max))
    else:
        items.sort(key=lambda x: x[0].publish_date or date.min, reverse=True)

    stats = summarize([m for _, m in items if m]) if profile else {"eligible": 0, "uncertain": 0, "ineligible": 0}
    total = len(items)
    start = (page - 1) * page_size
    page_items = items[start : start + page_size]

    return {
        "items": [job_with_match(job, match) for job, match in page_items],
        "total": total,
        "page": page,
        "page_size": page_size,
        "stats": stats,
        "meta": _coverage_meta(db),
    }


@router.get("/jobs/{job_id}")
def job_detail(
    job_id: int,
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "岗位不存在"})
    profile = get_or_create_profile(db, user) if user else None
    match = match_job(profile, job) if profile else None
    return {
        "job": job_to_dict(job),
        "match": match,
        "source": {
            "url": job.source_url,
            "collected_at": job.collected_at.isoformat() if job.collected_at else None,
        },
        "disclaimer": "岗位信息以原公告为准，投递前请核对最新要求与截止时间。",
    }


@router.post("/match/run")
def run_match(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = get_or_create_profile(db, user)
    p_hash = _profile_hash(profile)
    jobs = db.query(Job).all()

    summary = {"eligible": 0, "uncertain": 0, "ineligible": 0}
    for job in jobs:
        match = match_job(profile, job)
        summary[{"ELIGIBLE": "eligible", "UNCERTAIN": "uncertain", "NOT_ELIGIBLE": "ineligible"}[match["verdict"]]] += 1
        row = (
            db.query(MatchResult)
            .filter(MatchResult.user_id == user.id, MatchResult.job_id == job.id)
            .first()
        )
        if not row:
            row = MatchResult(user_id=user.id, job_id=job.id)
            db.add(row)
        row.verdict = match["verdict"]
        row.confidence = match["confidence"]
        row.reasons_json = match["reasons"]
        row.missing_json = match["missing"]
        row.evidence_json = {r["condition"]: r["evidence"] for r in match["reasons"]}
        row.profile_hash = p_hash
    db.commit()

    return {
        "total": len(jobs),
        **summary,
        "profile_hash": p_hash,
    }


@router.get("/meta/coverage")
def coverage(db: Session = Depends(get_db)):
    meta = _coverage_meta(db)
    if not meta:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "暂无采集数据"})
    return {"source": "https://www.zhidianmijin.com.cn", **meta}
