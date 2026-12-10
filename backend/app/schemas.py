"""请求体 Schema。"""
from typing import Any

from pydantic import BaseModel, Field


class RegisterIn(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=6, max_length=128)
    email: str | None = None
    display_name: str | None = None


class LoginIn(BaseModel):
    username: str
    password: str


class ProfileIn(BaseModel):
    name: str | None = None
    gender: str | None = None
    birth_date: str | None = None
    education: str | None = None
    degree: str | None = None
    school: str | None = None
    major: str | None = None
    graduation_month: str | None = None
    is_fresh_graduate: bool | None = None
    political_status: str | None = None
    hometown: str | None = None
    language_level: str | None = None
    target_cities: list[str] | None = None
    expected_industry: str | None = None


class ResumeConfirmIn(BaseModel):
    fields: dict[str, Any] = Field(default_factory=dict)
    apply_to_profile: bool = True


class SessionIn(BaseModel):
    title: str | None = None


class ChatIn(BaseModel):
    session_id: int | None = None
    message: str = Field(min_length=1, max_length=4000)
