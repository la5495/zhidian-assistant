"""依赖注入：当前用户等。"""
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .models import User
from .security import decode_token


def _unauthorized(message: str = "请先登录") -> HTTPException:
    return HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "message": message})


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(settings.cookie_name) or request.headers.get("X-Token")
    if not token:
        raise _unauthorized()
    user_id = decode_token(token)
    if not user_id:
        raise _unauthorized("登录已过期，请重新登录")
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise _unauthorized("账号不存在或已停用")
    return user


def get_optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    token = request.cookies.get(settings.cookie_name) or request.headers.get("X-Token")
    if not token:
        return None
    user_id = decode_token(token)
    return db.get(User, user_id) if user_id else None
