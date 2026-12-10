"""简历上传、解析、确认。"""
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import Profile, Resume, User
from ..schemas import ResumeConfirmIn
from ..services.matching import profile_completeness
from ..services.resume_parser import extract_text, parse_resume
from .profile import get_or_create_profile, profile_dict

router = APIRouter(prefix="/api/resume", tags=["resume"])

MAX_SIZE = 10 * 1024 * 1024
ALLOWED = {".pdf", ".docx"}

COMPARE_FIELDS = ["education", "major", "graduation_month", "political_status", "language_level", "target_cities"]


def _fix_filename(name: str | None) -> str:
    """部分客户端以 latin-1 传中文文件名，尝试还原为 UTF-8。"""
    if not name:
        return "resume"
    try:
        return name.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return name


def _conflicts(profile: Profile, parsed: dict) -> list[dict]:
    conflicts = []
    for field in COMPARE_FIELDS:
        profile_value = getattr(profile, field, None)
        resume_value = parsed.get(field)
        if profile_value in (None, "", []) or resume_value in (None, "", []):
            continue
        if isinstance(profile_value, list) and isinstance(resume_value, list):
            if set(profile_value) != set(resume_value):
                conflicts.append({"field": field, "profile_value": profile_value, "resume_value": resume_value})
        elif profile_value != resume_value:
            conflicts.append({"field": field, "profile_value": profile_value, "resume_value": resume_value})
    return conflicts


@router.post("/upload")
async def upload_resume(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    filename = _fix_filename(file.filename)
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(status_code=422, detail={"code": "UNSUPPORTED_FILE", "message": "仅支持 PDF / DOCX 简历"})

    content = await file.read()
    if len(content) > MAX_SIZE:
        raise HTTPException(status_code=413, detail={"code": "FILE_TOO_LARGE", "message": "文件不能超过 10MB"})

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    saved = upload_dir / f"{uuid.uuid4().hex}{suffix}"
    saved.write_bytes(content)

    try:
        text = extract_text(saved)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=422, detail={"code": "PARSE_FAILED", "message": f"简历文本提取失败：{exc}"}) from exc
    if not text.strip():
        raise HTTPException(status_code=422, detail={"code": "EMPTY_DOCUMENT", "message": "未能从简历中提取到文字（可能是扫描件）"})

    parsed = await parse_resume(text)
    profile = get_or_create_profile(db, user)

    resume = Resume(
        user_id=user.id,
        filename=filename or saved.name,
        file_path=str(saved),
        file_size=len(content),
        mime_type=file.content_type,
        raw_text=text,
        parsed_json=parsed["parsed"],
        confidence_json=parsed["confidence"],
        source_quotes_json=parsed["source_quotes"],
        status="parsed",
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)

    return {
        "resume_id": resume.id,
        "filename": resume.filename,
        "parsed": parsed["parsed"],
        "confidence": parsed["confidence"],
        "source_quotes": parsed["source_quotes"],
        "parser": parsed.get("parser", "regex"),  # llm=模型解析 / regex=规则兜底，前端要如实标注
        "conflicts": _conflicts(profile, parsed["parsed"]),
    }


@router.get("/latest")
def latest_resume(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resume = (
        db.query(Resume)
        .filter(Resume.user_id == user.id)
        .order_by(Resume.created_at.desc())
        .first()
    )
    if not resume:
        return {"resume": None}
    return {
        "resume": {
            "resume_id": resume.id,
            "filename": resume.filename,
            "parsed": resume.parsed_json,
            "confidence": resume.confidence_json,
            "source_quotes": resume.source_quotes_json,
            "status": resume.status,
        }
    }


@router.put("/{resume_id}/confirm")
def confirm_resume(
    resume_id: int,
    body: ResumeConfirmIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resume = db.query(Resume).filter(Resume.id == resume_id, Resume.user_id == user.id).first()
    if not resume:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "简历不存在"})

    profile = get_or_create_profile(db, user)
    applied = list(body.fields.keys())
    if body.apply_to_profile:
        for key, value in body.fields.items():
            if hasattr(profile, key) and key not in ("id", "user_id", "resume_id"):
                setattr(profile, key, value)

    merged = dict(resume.parsed_json or {})
    merged.update(body.fields)
    resume.parsed_json = merged
    resume.status = "confirmed"
    profile.resume_id = resume.id
    db.commit()
    db.refresh(profile)

    return {
        "profile": profile_dict(profile),
        "profile_completeness": profile_completeness(profile),
        "applied_fields": applied,
    }
