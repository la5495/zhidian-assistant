"""认证：注册 / 登录 / 登出 / 当前用户。"""
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import Profile, User
from ..schemas import LoginIn, RegisterIn
from ..security import create_token, decode_token, hash_password, verify_password
from ..services.matching import profile_completeness

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _detail(db: Session, user: User) -> dict:
    profile = db.query(Profile).filter(Profile.user_id == user.id).first()
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "profile": {
            "name": profile.name if profile else None,
            "education": profile.education if profile else None,
            "major": profile.major if profile else None,
            "graduation_month": profile.graduation_month if profile else None,
            "target_cities": profile.target_cities if profile else [],
        },
        "profile_completeness": profile_completeness(profile),
    }


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        max_age=settings.token_expire_days * 86400,
        httponly=True,
        samesite="lax",
        path="/",
    )


@router.post("/register")
def register(body: RegisterIn, response: Response, db: Session = Depends(get_db)):
    exists = db.query(User).filter(User.username == body.username).first()
    if exists:
        raise HTTPException(status_code=409, detail={"code": "CONFLICT", "message": "用户名已存在"})
    if body.email and db.query(User).filter(User.email == body.email).first():
        raise HTTPException(status_code=409, detail={"code": "CONFLICT", "message": "邮箱已被使用"})

    user = User(
        username=body.username,
        email=body.email,
        display_name=body.display_name or body.username,
        password_hash=hash_password(body.password),
    )
    db.add(user)
    db.flush()
    db.add(Profile(user_id=user.id))
    db.commit()
    db.refresh(user)

    token = create_token(user.id)
    _set_cookie(response, token)
    return {"user": _detail(db, user), "token": token}


@router.post("/login")
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == body.username).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail={"code": "INVALID_CREDENTIALS", "message": "账号或密码错误"})
    token = create_token(user.id)
    _set_cookie(response, token)
    return {"user": _detail(db, user), "token": token}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(settings.cookie_name, path="/")
    return {"ok": True}


@router.get("/session")
def session(request: Request, db: Session = Depends(get_db)):
    """公开接口：未登录返回 user=null，避免前端收到 401。"""
    token = request.cookies.get(settings.cookie_name) or request.headers.get("X-Token")
    user_id = decode_token(token) if token else None
    user = db.get(User, user_id) if user_id else None
    if not user or not user.is_active:
        return {"user": None}
    return {"user": _detail(db, user)}


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"user": _detail(db, user)}
