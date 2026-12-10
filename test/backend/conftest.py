"""pytest 全局配置：使用临时数据库，关闭真实模型调用。"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

TMP_DIR = Path(tempfile.mkdtemp(prefix="zdmj_test_"))
os.environ["DATABASE_URL"] = f"sqlite:///{(TMP_DIR / 'test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(TMP_DIR / "uploads")
os.environ["APP_SECRET"] = "test-secret-0123456789-abcdefghijklmnopqrstuvwxyz"
# 测试环境禁用真实模型，走确定性降级逻辑
os.environ["DEEPSEEK_API_KEY"] = ""
os.environ["DEEPSEEK_BASE_URL"] = "http://127.0.0.1:9/v1"

import pytest  # noqa: E402


@pytest.fixture(scope="session")
def app_client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as client:
        yield client


@pytest.fixture(scope="session")
def auth_client(app_client):
    resp = app_client.post("/api/auth/login", json={"username": "remind", "password": "123456"})
    assert resp.status_code == 200, resp.text
    return app_client
