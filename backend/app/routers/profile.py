"""求职档案。"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Profile, User
from ..schemas import ProfileIn
from ..services.matching import profile_completeness

router = APIRouter(prefix="/api/profile", tags=["profile"])


def profile_dict(profile: Profile | None) -> dict | None:
    if not profile:
        return None
    return {
        "name": profile.name,
        "gender": profile.gender,
        "birth_date": profile.birth_date,
        "education": profile.education,
        "degree": profile.degree,
        "school": profile.school,
        "major": profile.major,
        "graduation_month": profile.graduation_month,
        "is_fresh_graduate": profile.is_fresh_graduate,
        "political_status": profile.political_status,
        "hometown": profile.hometown,
        "language_level": profile.language_level,
        "target_cities": profile.target_cities or [],
        "expected_industry": profile.expected_industry,
    }


def get_or_create_profile(db: Session, user: User) -> Profile:
    profile = db.query(Profile).filter(Profile.user_id == user.id).first()
    if not profile:
        profile = Profile(user_id=user.id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


@router.get("")
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = get_or_create_profile(db, user)
    return {
        "profile": profile_dict(profile),
        "profile_completeness": profile_completeness(profile),
    }


@router.put("")
def update_profile(
    body: ProfileIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = get_or_create_profile(db, user)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(profile, key, value)
    db.commit()
    db.refresh(profile)
    return {
        "profile": profile_dict(profile),
        "profile_completeness": profile_completeness(profile),
    }
