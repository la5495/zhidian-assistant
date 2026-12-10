"""资格匹配引擎单元测试。"""
from datetime import date
from types import SimpleNamespace

from app.services.matching import match_job


def profile(**overrides):
    data = {
        "name": "林晓",
        "gender": "女",
        "birth_date": "2004-05",
        "education": "本科",
        "degree": "学士",
        "school": "上海大学",
        "major": "市场营销",
        "graduation_month": "2026-06",
        "is_fresh_graduate": True,
        "political_status": "群众",
        "hometown": "浙江杭州",
        "language_level": "CET-6",
        "target_cities": ["上海", "杭州"],
        "expected_industry": "互联网",
    }
    data.update(overrides)
    return SimpleNamespace(**data)


def job(**overrides):
    data = {
        "id": 1,
        "source_job_id": "job-1",
        "title": "达人运营实习生",
        "company": "抖音",
        "company_nature": "民营企业",
        "location": "上海",
        "education": "本科",
        "major_requirement": "市场营销、电商、数据分析",
        "recruit_type": "实习",
        "graduation_year": None,
        "political_status": None,
        "age_limit": None,
        "language_req": None,
        "work_experience": None,
        "deadline": None,
        "deadline_kind": "open_ended",
        "salary": None,
        "description": None,
        "source_url": "https://example.com/job-1",
        "is_expired": False,
    }
    data.update(overrides)
    return SimpleNamespace(**data)


def test_full_match_is_eligible():
    result = match_job(profile(), job())
    assert result["verdict"] == "ELIGIBLE"
    assert result["reasons"]
    assert all(r["evidence"] for r in result["reasons"])


def test_education_mismatch_is_not_eligible():
    result = match_job(profile(), job(education="硕士及以上"))
    assert result["verdict"] == "NOT_ELIGIBLE"
    assert any(r["condition"] == "学历" and r["status"] == "FAIL" for r in result["reasons"])


def test_major_mismatch_is_not_eligible():
    result = match_job(profile(), job(major_requirement="食品科学与工程、食品质量与安全"))
    assert result["verdict"] == "NOT_ELIGIBLE"
    assert any(r["condition"] == "专业" and r["status"] == "FAIL" for r in result["reasons"])


def test_social_recruit_is_not_eligible_for_fresh_graduate():
    result = match_job(profile(), job(recruit_type="社招"))
    assert result["verdict"] == "NOT_ELIGIBLE"
    assert any(r["condition"] == "招聘对象" and r["status"] == "FAIL" for r in result["reasons"])


def test_missing_major_is_uncertain():
    result = match_job(profile(), job(major_requirement=None))
    assert result["verdict"] == "UNCERTAIN"
    assert "岗位专业要求" in result["missing"]


def test_city_is_soft_preference_not_rejection():
    result = match_job(profile(), job(location="呼和浩特"))
    assert result["verdict"] == "ELIGIBLE"
    city_reason = next(r for r in result["reasons"] if r["condition"] == "工作地点")
    assert city_reason["soft"] is True
    assert city_reason["status"] == "UNKNOWN"


def test_expired_job_is_not_eligible():
    result = match_job(profile(), job(deadline=date(2020, 1, 1)))
    assert result["verdict"] == "NOT_ELIGIBLE"


def test_political_status_failure():
    result = match_job(profile(), job(political_status="中共党员"))
    assert result["verdict"] == "NOT_ELIGIBLE"
    assert any(r["condition"] == "政治面貌" and r["status"] == "FAIL" for r in result["reasons"])


def test_language_failure():
    result = match_job(profile(language_level="CET-4"), job(language_req="CET-6"))
    assert result["verdict"] == "NOT_ELIGIBLE"
    assert any(r["condition"] == "外语" and r["status"] == "FAIL" for r in result["reasons"])


def test_evidence_always_attached():
    result = match_job(profile(), job())
    assert result["reasons"]
    for reason in result["reasons"]:
        assert reason["evidence"]
