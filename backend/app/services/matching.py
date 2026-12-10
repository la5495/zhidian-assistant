"""资格匹配引擎：规则判定 + 证据引用。

原则：
- 任一硬性条件 FAIL -> NOT_ELIGIBLE
- 无 FAIL 但有 UNKNOWN -> UNCERTAIN
- 全部 PASS -> ELIGIBLE
- 城市是偏好（soft），不参与否决
- 每条结论都附带岗位原文
"""
import re
from datetime import date, datetime

from ..models import Job, Profile

EDU_RANK = {"博士": 4, "硕士": 3, "研究生": 3, "本科": 2, "学士": 2, "大专": 1, "专科": 1, "高中": 0}

# 择业期：央国企口径不统一，保守按 24 个月。只用于「校招能不能报」的粗判，
# 最终仍以原公告「招聘对象」条款为准（见 UI 的“以原公告为准”提示）。
FRESH_WINDOW_MONTHS = 24

MAJOR_GROUPS = [
    ["市场营销", "市场营", "营销", "工商管理", "电子商务", "电商", "运营", "广告", "新闻", "传播", "新媒体"],
    ["法学", "法律", "知识产权"],
    ["财务", "会计", "审计", "金融", "经济"],
    ["计算机", "软件", "信息工程", "信息安全", "数据科学", "人工智能", "大数据"],
    ["食品科学", "食品质量", "食品加工", "食品"],
    ["医药", "医学", "药学", "生物", "制药"],
    ["机械", "电气", "自动化", "土木", "建筑", "材料", "工程管理", "工科", "工程"],
    ["人力资源", "行政管理", "公共管理", "管理"],
    ["英语", "外语", "翻译"],
    ["设计", "视觉传达", "艺术"],
]

PROFILE_FIELDS = [
    "name", "gender", "birth_date", "education", "degree", "school", "major",
    "graduation_month", "is_fresh_graduate", "political_status", "hometown",
    "language_level", "target_cities", "expected_industry",
]


def profile_to_dict(profile: Profile | None) -> dict:
    if not profile:
        return {}
    data = {f: getattr(profile, f, None) for f in PROFILE_FIELDS}
    data["target_cities"] = data.get("target_cities") or []
    return data


def profile_completeness(profile: Profile | None) -> int:
    if not profile:
        return 0
    filled = 0
    for field in PROFILE_FIELDS:
        value = getattr(profile, field, None)
        if value not in (None, "", []):
            filled += 1
    return round(filled / len(PROFILE_FIELDS) * 100)


def _edu_rank(text: str | None):
    if not text:
        return None
    if "不限" in text:
        return "ANY"
    ranks = [v for k, v in EDU_RANK.items() if k in text]
    return max(ranks) if ranks else None


def _major_match(user_major: str | None, requirement: str | None) -> bool | None:
    if not requirement:
        return None
    if "不限" in requirement:
        return True
    if user_major and user_major in requirement:
        return True
    for group in MAJOR_GROUPS:
        user_in = bool(user_major) and any(k in user_major for k in group)
        req_in = any(k in requirement for k in group)
        if user_in and req_in:
            return True
    # 只写了“相关专业”且没有明确列举，视为信息不足
    if "相关专业" in requirement and not re.search(r"[、,，/]", requirement):
        return None
    return False


def _language_rank(text: str | None):
    if not text:
        return None
    if "CET-6" in text or "六级" in text:
        return 6
    if "CET-4" in text or "四级" in text:
        return 4
    m = re.search(r"雅思\s*([0-9.]+)", text)
    if m:
        return float(m.group(1))
    return None


def _age_from_birth(birth_date: str | None) -> int | None:
    if not birth_date:
        return None
    m = re.match(r"(\d{4})-(\d{2})", birth_date)
    if not m:
        return None
    year, month = int(m.group(1)), int(m.group(2))
    today = date.today()
    age = today.year - year - ((today.month, today.day) < (month, 1))
    return age


def graduate_identity(profile: dict) -> tuple[str, str]:
    """把「毕业时间 + 应届标记」折算成招聘口径的身份，返回 (身份, 依据)。

    身份 ∈ 在校生 / 应届 / 择业期内 / 往届 / 未知
    说明：择业期按 24 个月粗判，只用于「校招能不能报」，最终以原公告为准。
    """
    raw = (profile.get("graduation_month") or "")[:7]
    if not raw:
        return "未知", "你的毕业时间未填写"
    try:
        grad = datetime.strptime(raw, "%Y-%m")
    except ValueError:
        return "未知", f"毕业时间「{raw}」无法解析"

    today = date.today()
    if (grad.year, grad.month) > (today.year, today.month):
        return "在校生", f"预计 {raw} 毕业"
    months = (today.year - grad.year) * 12 + (today.month - grad.month)
    if profile.get("is_fresh_graduate"):
        return "应届", f"{raw} 毕业，档案标注为应届"
    if months <= FRESH_WINDOW_MONTHS:
        return "择业期内", f"{raw} 毕业，未超过 {FRESH_WINDOW_MONTHS} 个月择业期"
    return "往届", f"{raw} 毕业，已超过 {FRESH_WINDOW_MONTHS} 个月择业期"



def match_job(profile: Profile | None, job: Job) -> dict:
    p = profile_to_dict(profile)
    reasons: list[dict] = []
    missing: list[str] = []

    def add(condition, status, requirement, user_value, evidence, soft=False, miss=None):
        reason = {
            "condition": condition,
            "status": status,  # PASS / FAIL / UNKNOWN
            "job_requirement": requirement,
            "user_value": user_value,
            "evidence": evidence,
            "soft": soft,
        }
        reasons.append(reason)
        if status == "UNKNOWN" and miss and not soft and miss not in missing:
            missing.append(miss)

    # 1. 学历
    req_rank = _edu_rank(job.education)
    user_rank = _edu_rank(p.get("education"))
    if req_rank is None:
        add("学历", "UNKNOWN", job.education or "未获取", p.get("education"), "岗位学历要求未获取（公开摘要缺失）", miss="岗位学历要求")
    elif req_rank == "ANY":
        add("学历", "PASS", job.education, p.get("education"), f"岗位原文：学历「{job.education}」")
    elif user_rank is None:
        add("学历", "UNKNOWN", job.education, "未填写", f"岗位原文：学历「{job.education}」", miss="你的学历信息")
    elif user_rank >= req_rank:
        add("学历", "PASS", job.education, p.get("education"), f"岗位原文：学历「{job.education}」")
    else:
        add("学历", "FAIL", job.education, p.get("education"), f"岗位原文：学历「{job.education}」")

    # 2. 专业
    major_ok = _major_match(p.get("major"), job.major_requirement)
    if not job.major_requirement:
        add("专业", "UNKNOWN", "未获取", p.get("major"), "岗位专业要求未获取（公开摘要缺失）", miss="岗位专业要求")
    elif major_ok is True:
        add("专业", "PASS", job.major_requirement, p.get("major"), f"岗位原文：{job.major_requirement}")
    elif major_ok is None:
        add("专业", "UNKNOWN", job.major_requirement, p.get("major"), f"岗位原文：{job.major_requirement}", miss="专业是否属于「相关专业」")
    else:
        add("专业", "FAIL", job.major_requirement, p.get("major"), f"岗位原文：{job.major_requirement}")

    # 3. 招聘对象（必须看用户真实身份，不能写死“应届/在校生”）
    identity, identity_reason = graduate_identity(p)
    rt = (job.recruit_type or "").strip()
    if not rt:
        add("招聘对象", "UNKNOWN", "未获取", identity,
            "岗位招聘类型未获取（公开摘要缺失）", miss="岗位招聘类型（校招/社招/实习）")
    elif "实习" in rt:
        if identity in ("在校生", "应届"):
            add("招聘对象", "PASS", rt, identity, f"岗位原文：招聘类型「{rt}」；你：{identity_reason}")
        else:
            add("招聘对象", "UNKNOWN", rt, identity,
                f"岗位原文：招聘类型「{rt}」，实习岗通常限在校生；你：{identity_reason}",
                miss="实习岗是否接受已毕业者")
    elif "校招" in rt or "应届" in rt:
        if identity in ("在校生", "应届", "择业期内"):
            add("招聘对象", "PASS", rt, identity, f"岗位原文：招聘类型「{rt}」；你：{identity_reason}")
        elif identity == "往届":
            add("招聘对象", "FAIL", rt, identity,
                f"岗位原文：招聘类型「{rt}」，面向应届毕业生；你：{identity_reason}")
        else:
            add("招聘对象", "UNKNOWN", rt, identity,
                f"岗位原文：招聘类型「{rt}」；{identity_reason}", miss="你的应届 / 往届身份")
    elif "社招" in rt:
        if identity == "往届":
            add("招聘对象", "PASS", rt, identity, f"岗位原文：招聘类型「{rt}」；你：{identity_reason}")
        else:
            add("招聘对象", "FAIL", rt, identity,
                f"岗位原文：招聘类型「{rt}」，面向有工作经验者；你：{identity_reason}")
    else:
        add("招聘对象", "UNKNOWN", rt, identity,
            f"岗位原文：招聘类型「{rt}」", miss="岗位是否接受应届 / 往届")

    # 4. 毕业年份
    if job.graduation_year:
        years = re.findall(r"20\d{2}", job.graduation_year)
        user_year = (p.get("graduation_month") or "")[:4]
        if years and user_year and user_year not in years:
            add("毕业年份", "FAIL", job.graduation_year, p.get("graduation_month"), f"岗位原文：毕业年份「{job.graduation_year}」")
        elif user_year:
            add("毕业年份", "PASS", job.graduation_year, p.get("graduation_month"), f"岗位原文：毕业年份「{job.graduation_year}」")
        else:
            add("毕业年份", "UNKNOWN", job.graduation_year, "未填写", f"岗位原文：毕业年份「{job.graduation_year}」", miss="你的毕业时间")

    # 5. 政治面貌
    if job.political_status:
        req = job.political_status
        user_ps = p.get("political_status")
        if "党员" in req and "共青团员" not in req:
            if user_ps in ("中共党员", "党员"):
                add("政治面貌", "PASS", req, user_ps, f"岗位原文：政治面貌「{req}」")
            elif user_ps:
                add("政治面貌", "FAIL", req, user_ps, f"岗位原文：政治面貌「{req}」")
            else:
                add("政治面貌", "UNKNOWN", req, "未填写", f"岗位原文：政治面貌「{req}」", miss="你的政治面貌")
        elif user_ps:
            add("政治面貌", "PASS", req, user_ps, f"岗位原文：政治面貌「{req}」")
        else:
            add("政治面貌", "UNKNOWN", req, "未填写", f"岗位原文：政治面貌「{req}」", miss="你的政治面貌")

    # 6. 外语
    if job.language_req:
        req_lang = _language_rank(job.language_req)
        user_lang = _language_rank(p.get("language_level"))
        if req_lang and user_lang and user_lang < req_lang:
            add("外语", "FAIL", job.language_req, p.get("language_level"), f"岗位原文：外语要求「{job.language_req}」")
        elif user_lang:
            add("外语", "PASS", job.language_req, p.get("language_level"), f"岗位原文：外语要求「{job.language_req}」")
        else:
            add("外语", "UNKNOWN", job.language_req, "未填写", f"岗位原文：外语要求「{job.language_req}」", miss="你的外语等级")

    # 7. 年龄
    if job.age_limit:
        m = re.search(r"(\d{2})\s*(?:周岁|岁)", job.age_limit)
        age = _age_from_birth(p.get("birth_date"))
        if m and age is not None:
            if age > int(m.group(1)):
                add("年龄", "FAIL", job.age_limit, f"{age} 岁", f"岗位原文：年龄「{job.age_limit}」")
            else:
                add("年龄", "PASS", job.age_limit, f"{age} 岁", f"岗位原文：年龄「{job.age_limit}」")
        elif age is None:
            add("年龄", "UNKNOWN", job.age_limit, "未填写", f"岗位原文：年龄「{job.age_limit}」", miss="你的出生年月")

    # 8. 截止时间
    if job.is_expired or (job.deadline and job.deadline < date.today()):
        add("截止时间", "FAIL", str(job.deadline), "-", f"报名截止日期：{job.deadline}")
    elif job.deadline:
        add("截止时间", "PASS", str(job.deadline), "-", f"报名截止日期：{job.deadline}")
    elif (job.deadline_kind or "") == "open_ended":
        add("截止时间", "PASS", "无固定截止", "-", "岗位标注：无固定截止日期")
    else:
        add("截止时间", "UNKNOWN", "未标注", "-", "岗位未标注截止日期，投递前请核对", soft=True)

    # 9. 城市（偏好，不参与否决）
    target_cities = p.get("target_cities") or []
    if job.location and target_cities:
        hit = any(city in job.location for city in target_cities)
        add("工作地点", "PASS" if hit else "UNKNOWN", job.location, "、".join(target_cities),
            f"岗位原文：工作地点「{job.location}」", soft=True)

    # 10. 数据完整度（提示，不参与否决）
    if not job.description:
        add("数据完整度", "UNKNOWN", "公开摘要", "-",
            "当前为公开摘要，完整岗位要求需登录原站核对", soft=True)

    critical = [r for r in reasons if not r.get("soft")]
    if any(r["status"] == "FAIL" for r in critical):
        verdict = "NOT_ELIGIBLE"
        confidence = 0.2
    elif any(r["status"] == "UNKNOWN" for r in critical):
        verdict = "UNCERTAIN"
        confidence = 0.55
    else:
        verdict = "ELIGIBLE"
        confidence = 0.9

    return {
        "job_id": job.id,
        "source_job_id": job.source_job_id,
        "verdict": verdict,
        "confidence": round(confidence, 2),
        "reasons": reasons,
        "missing": missing,
    }


def summarize(matches: list[dict]) -> dict:
    stats = {"eligible": 0, "uncertain": 0, "ineligible": 0}
    for m in matches:
        if m["verdict"] == "ELIGIBLE":
            stats["eligible"] += 1
        elif m["verdict"] == "UNCERTAIN":
            stats["uncertain"] += 1
        else:
            stats["ineligible"] += 1
    return stats


VERDICT_ORDER = {"ELIGIBLE": 0, "UNCERTAIN": 1, "NOT_ELIGIBLE": 2}
