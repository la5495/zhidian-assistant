"""对话召回与降级可见性测试。

背景：修复前 `context_jobs = matched[:8]`，与用户问什么无关，
导致问「杭州有哪些岗位」时对 7 条数据回答「共有 3 个」。
"""
from types import SimpleNamespace

from app.services.chat_service import (
    build_context,
    extract_filters,
    filter_pool,
    known_city_names,
)


def make_job(location="杭州市", recruit_type="校招", title="测试岗"):
    return SimpleNamespace(
        location=location,
        recruit_type=recruit_type,
        title=title,
        company="测试公司",
        education="本科",
        major_requirement=None,
        deadline=None,
        deadline_kind="open_ended",
        source_url=None,
        source_policy_class="official",
    )


def make_match(verdict="UNCERTAIN"):
    return {"verdict": verdict, "reasons": [], "missing": []}


def test_extract_filters_city():
    cities = ["杭州", "北京", "上海"]
    assert extract_filters("杭州有哪些岗位？都列出来", cities)["cities"] == ["杭州"]
    assert extract_filters("北京和上海的岗位各有多少", cities)["cities"] == ["北京", "上海"]
    assert extract_filters("有哪些岗位", cities)["cities"] == []


def test_extract_filters_recruit_type():
    assert extract_filters("有哪些实习岗位", ["杭州"])["types"] == ["实习"]
    assert extract_filters("校招能报吗", ["杭州"])["types"] == ["校招"]


def test_known_city_names_normalizes_location():
    jobs = [
        make_job("杭州市"),
        make_job("北京市, 沙特阿拉伯, 肯尼亚"),
        make_job("上海市·青浦区"),
        make_job("全国"),
    ]
    names = known_city_names(jobs)
    assert "杭州" in names
    assert "北京" in names
    assert "上海" in names          # 「上海市·青浦区」要能拆成上海
    assert "杭州市" not in names     # 去掉“市”后缀


def test_filter_pool_by_city_and_type():
    pool = [
        (make_job("杭州市", "校招"), make_match("ELIGIBLE")),
        (make_job("杭州市", "社招"), make_match("NOT_ELIGIBLE")),
        (make_job("北京市", "校招"), make_match("UNCERTAIN")),
    ]
    only_city = filter_pool(pool, {"cities": ["杭州"], "types": []})
    assert len(only_city) == 2

    city_and_type = filter_pool(pool, {"cities": ["杭州"], "types": ["校招"]})
    assert len(city_and_type) == 1
    assert city_and_type[0][0].location == "杭州市"

    assert filter_pool(pool, {"cities": [], "types": []}) == pool


def test_context_header_reports_total_not_shown():
    jobs = [(make_job(f"杭州市{i}"), make_match()) for i in range(3)]
    header = "【检索条件】城市=杭州；库中符合 7 条，以下展示 3 条。 另有 4 条未展示。"
    ctx = build_context(jobs, header=header)
    assert "符合 7 条" in ctx      # 口径必须进上下文，模型才不会说“只有 3 个”
    assert "另有 4 条未展示" in ctx
    assert ctx.count("测试岗") == 3
