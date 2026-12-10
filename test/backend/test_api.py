"""后端接口测试。"""
from io import BytesIO

from docx import Document
from fastapi.testclient import TestClient

from app.main import app


def test_health(app_client):
    resp = app_client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_unauthorized_profile():
    with TestClient(app) as client:
        resp = client.get("/api/profile")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "UNAUTHORIZED"


def test_review_account_login(app_client):
    resp = app_client.post("/api/auth/login", json={"username": "remind", "password": "123456"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["user"]["username"] == "remind"
    assert data["token"]


def test_wrong_password(app_client):
    resp = app_client.post("/api/auth/login", json={"username": "remind", "password": "wrong-pass"})
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_public_jobs(app_client):
    resp = app_client.get("/api/jobs?page_size=5")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1
    assert data["items"][0]["title"]
    assert data["meta"]["coverage_note"]


def test_authenticated_jobs_have_match(auth_client):
    resp = auth_client.get("/api/jobs?verdict=ELIGIBLE&page_size=5")
    assert resp.status_code == 200
    data = resp.json()
    assert data["stats"]
    for item in data["items"]:
        assert item["match"]["verdict"] == "ELIGIBLE"
        assert item["match"]["reasons"]


def test_job_detail_has_evidence(auth_client):
    listing = auth_client.get("/api/jobs?verdict=ELIGIBLE&page_size=1").json()
    job_id = listing["items"][0]["id"]
    resp = auth_client.get(f"/api/jobs/{job_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["match"]["verdict"] == "ELIGIBLE"
    # 演示数据没有原文链接，但有 is_demo 标记；真实岗位必须有 https 链接
    assert data["job"]["source_url"].startswith("https://") or data["job"]["is_demo"]
    for reason in data["match"]["reasons"]:
        assert reason["evidence"]


def test_profile_update_and_match_run(auth_client):
    resp = auth_client.put(
        "/api/profile",
        json={"target_cities": ["上海", "杭州"], "political_status": "群众"},
    )
    assert resp.status_code == 200
    assert resp.json()["profile"]["target_cities"] == ["上海", "杭州"]

    run = auth_client.post("/api/match/run")
    assert run.status_code == 200
    data = run.json()
    assert data["total"] >= 1
    assert data["eligible"] + data["uncertain"] + data["ineligible"] == data["total"]


def test_register_new_user():
    # 用独立客户端，避免覆盖共享客户端的登录态
    with TestClient(app) as client:
        resp = client.post(
            "/api/auth/register",
            json={"username": "student_test_01", "password": "123456", "email": "s1@example.com"},
        )
    assert resp.status_code in (200, 409)
    if resp.status_code == 409:
        return
    data = resp.json()
    assert data["user"]["username"] == "student_test_01"


def test_chat_stream_fallback(auth_client):
    with auth_client.stream(
        "POST",
        "/api/chat/stream",
        json={"message": "上海有哪些我能报的岗位？"},
    ) as resp:
        assert resp.status_code == 200
        body = "".join(resp.iter_text())
    assert "event: meta" in body
    assert "event: delta" in body
    assert "event: jobs" in body
    assert "event: done" in body


def test_resume_upload_and_confirm(auth_client):
    doc = Document()
    for line in [
        "林晓",
        "专业：市场营销",
        "上海大学 本科",
        "预计 2026 年 6 月毕业",
        "CET-6 562 分",
        "政治面貌：共青团员",
        "期望城市：上海、杭州",
    ]:
        doc.add_paragraph(line)
    buf = BytesIO()
    doc.save(buf)

    resp = auth_client.post(
        "/api/resume/upload",
        files={
            "file": (
                "林晓简历.docx",
                buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["resume_id"]
    assert data["parsed"]["name"] == "林晓"
    assert data["parsed"]["major"] == "市场营销"
    assert data["parsed"]["education"] == "本科"

    confirm = auth_client.put(
        f"/api/resume/{data['resume_id']}/confirm",
        json={"fields": {"education": "本科", "major": "市场营销"}, "apply_to_profile": True},
    )
    assert confirm.status_code == 200
    assert confirm.json()["profile"]["major"] == "市场营销"


def test_chat_degraded_is_visible(auth_client):
    """没有模型 key 时必须显式发 degraded 事件，而不是静默换成模板回复。"""
    resp = auth_client.post("/api/chat/stream", json={"message": "你好"})
    assert resp.status_code == 200
    assert "event: degraded" in resp.text
    assert "本地规则回复" in resp.text


def test_resume_reports_parser_source(auth_client):
    """简历解析必须告诉前端这次是模型解析还是正则兜底。"""
    doc = Document()
    doc.add_paragraph("林晓")
    doc.add_paragraph("专业：市场营销")
    buf = BytesIO()
    doc.save(buf)
    resp = auth_client.post(
        "/api/resume/upload",
        files={
            "file": (
                "parser.docx",
                buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert resp.status_code == 200, resp.text
    # 测试环境无模型 key，应标记为 regex
    assert resp.json()["parser"] == "regex"
