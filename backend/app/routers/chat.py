"""对话会话与 SSE 流式接口。"""
import asyncio
import logging
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..database import SessionLocal, get_db
from ..deps import get_current_user
from ..models import ChatMessage, ChatSession, Job, User
from ..schemas import ChatIn, SessionIn
from ..services.chat_service import (
    build_messages,
    extract_filters,
    fallback_reply,
    filter_pool,
    known_city_names,
    pick_recommendations,
    sse,
)
from ..services.llm import stream_chat
from ..services.matching import VERDICT_ORDER, match_job
from ..services.serializers import job_with_match
from .profile import get_or_create_profile

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["chat"])


def _owned_session(db: Session, user: User, session_id: int) -> ChatSession:
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.user_id == user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "会话不存在"})
    return session


@router.get("/sessions")
def list_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == user.id)
        .order_by(ChatSession.updated_at.desc())
        .all()
    )
    return {
        "items": [
            {"id": s.id, "title": s.title, "updated_at": s.updated_at.isoformat() if s.updated_at else None}
            for s in rows
        ]
    }


@router.post("/sessions")
def create_session(body: SessionIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    session = ChatSession(user_id=user.id, title=body.title or "新对话")
    db.add(session)
    db.commit()
    db.refresh(session)
    return {"id": session.id, "title": session.title}


@router.get("/sessions/{session_id}/messages")
def session_messages(session_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _owned_session(db, user, session_id)
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    return {
        "items": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "citations": m.citations_json or [],
                "jobs": m.jobs_json or [],
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in rows
        ]
    }


@router.delete("/sessions/{session_id}")
def delete_session(session_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    session = _owned_session(db, user, session_id)
    db.query(ChatMessage).filter(ChatMessage.session_id == session.id).delete()
    db.delete(session)
    db.commit()
    return {"ok": True}


@router.post("/stream")
async def stream(
    body: ChatIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if body.session_id:
        session = _owned_session(db, user, body.session_id)
    else:
        title = body.message.strip()[:24] or "新对话"
        session = ChatSession(user_id=user.id, title=title)
        db.add(session)
        db.commit()
        db.refresh(session)

    session_id = session.id

    # 读取历史（在保存本条用户消息之前）
    history_rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    history = [{"role": m.role, "content": m.content} for m in history_rows[-10:]]

    # 保存用户消息
    db.add(ChatMessage(session_id=session_id, role="user", content=body.message))
    session.updated_at = datetime.utcnow()
    db.commit()

    profile = get_or_create_profile(db, user)
    jobs = db.query(Job).all()
    matched = [(job, match_job(profile, job)) for job in jobs]

    # 先按这句话抽条件检索，再取前 8 条喂给模型（不再无条件掐前 8）
    filters = extract_filters(body.message, known_city_names(jobs))
    pool = filter_pool(matched, filters)
    if not pool:  # 条件太严召不到，退化成全量，别让模型没数据
        pool = matched
        filters = {"cities": [], "types": []}
    pool.sort(key=lambda x: (VERDICT_ORDER.get(x[1]["verdict"], 3), x[0].deadline or date.max))
    context_jobs = pool[:8]

    cities_text = "、".join(filters["cities"]) or "不限"
    types_text = "、".join(filters["types"]) or "不限"
    header = (
        f"【检索口径｜内部提示，不要复述这句话】城市={cities_text}；招聘类型={types_text}；"
        f"符合 {len(pool)} 条，本次列出 {len(context_jobs)} 条。"
    )
    if len(pool) > len(context_jobs):
        rest = len(pool) - len(context_jobs)
        header += f" 其余 {rest} 条未列出，回答时用“符合的有 {len(pool)} 条，这里先列 {len(context_jobs)} 条”这种自然说法。"

    messages = build_messages(profile, context_jobs, history, body.message, context_header=header)

    async def event_generator():
        chunks: list[str] = []
        yield sse("meta", {"session_id": session_id})

        try:
            async for delta in stream_chat(messages):
                chunks.append(delta)
                yield sse("delta", {"text": delta})
        except Exception as exc:  # noqa: BLE001  模型不可用时降级，但必须让前端知道
            logger.warning("模型调用失败，已降级为规则回复：%s", exc)
            yield sse(
                "degraded",
                {
                    "reason": "模型服务暂不可用，以下为本地规则回复（不含模型理解能力）",
                    "detail": str(exc)[:160],
                },
            )
            text = fallback_reply(profile, pool, body.message)
            for i in range(0, len(text), 12):
                piece = text[i : i + 12]
                chunks.append(piece)
                yield sse("delta", {"text": piece})
                await asyncio.sleep(0.02)

        full_text = "".join(chunks)
        recs = pick_recommendations(body.message, matched, 3)
        items = [job_with_match(job, match) for job, match in recs]
        yield sse("jobs", {"items": items})

        message_id = None
        gdb = SessionLocal()
        try:
            msg = ChatMessage(
                session_id=session_id,
                role="assistant",
                content=full_text,
                jobs_json=items,
                citations_json=[
                    {"job_id": job.id, "title": job.title, "source_url": job.source_url}
                    for job, _ in recs
                ],
            )
            gdb.add(msg)
            sess = gdb.get(ChatSession, session_id)
            if sess:
                sess.updated_at = datetime.utcnow()
            gdb.commit()
            message_id = msg.id
        finally:
            gdb.close()

        yield sse("done", {"message_id": message_id})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
