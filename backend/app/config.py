"""应用配置：全部来自环境变量 / .env。"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "职点迷津 AI 求职助手"
    app_version: str = "1.0.0"
    app_secret: str = "dev-secret-change-me-please"

    database_url: str = "sqlite:///./app.db"
    upload_dir: str = "./uploads"

    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com/v1"
    deepseek_model: str = "deepseek-flash"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    review_username: str = "remind"
    review_password: str = "123456"

    cookie_name: str = "zdmj_token"
    token_expire_days: int = 7

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
