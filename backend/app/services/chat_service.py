"""对话上下文、系统提示、降级回复与 SSE 工具。"""
import json
import re
from datetime import date

from ..models import Job, Profile
from .matching import profile_to_dict, VERDICT_ORDER

SYSTEM_PROMPT = """你是「小雁」，职点迷津的 AI 求职助手，服务大学生找央国企等岗位。

必须遵守的规则：
1. 只基于下面提供的【求职者档案】和【岗位数据】回答，不编造岗位、公司或政策。
2. 推荐岗位时必须给出判定：可报名 / 需确认 / 不可报名，并引用岗位原文作为依据。
3. 关键信息缺失时，明确说“需要确认”，不要猜测，也不要把“看起来相关”说成“你能报”。
4. 不预测录取概率，不承诺结果；提醒用户以原始公告为准。
5. 回答使用简体中文，简洁、具体、分点说明，不要输出 Markdown 表格。
6. 岗位数据中标注为「演示模拟」的是模拟数据，不是职点迷津真实岗位；提到时必须明确说明。
7. 上下文开头会给出「符合 N 条，本次列出 M 条」。当 M < N 时，用“符合的有 N 条，这里先列 M 条”这种自然说法，
   不要复述、也不要逐字引用这行内部提示，更不要说出“不能声称”之类的话。
8. 你只看到被检索出来的岗位，不等于库里只有这些。涉及“某个城市/方向有哪些岗位”时，按第 7 条口径回答。
"""


def _profile_text(profile: Profile | None) -> str:
    data = profile_to_dict(profile)
    if not data:
        return "（尚未填写档案）"
    parts = []
    labels = {
        "name": "姓名", "education": "学历", "school": "学校", "major": "专业",
        "graduation_month": "毕业时间", "is_fresh_graduate": "应届", "political_status": "政治面貌",
        "language_level": "外语", "target_cities": "意向城市", "hometown": "生源地",
    }
    for key, label in labels.items():
        value = data.get(key)
        if value not in (None, "", []):
            if isinstance(value, list):
                value = "、".join(value)
            elif isinstance(value, bool):
                value = "是" if value else "否"
            parts.append(f"{label}：{value}")
    return "；".join(parts) if parts else "（档案信息较少）"


def known_city_names(jobs: list[Job]) -> list[str]:
    """从岗位工作地点里抽出可用城市名（去掉“市”、拆开多地点）。"""
    names: set[str] = set()
    for job in jobs:
        for seg in re.split(r"[,，、/·]", job.location or ""):
            seg = seg.strip()
            if 2 <= len(seg) <= 8:
                names.add(seg.rstrip("市"))
    return sorted(names)


def extract_filters(user_text: str, cities: list[str]) -> dict:
    """从用户这句话里抽出城市 / 招聘类型，用于先检索再回答（不再掐前 8 条）。"""
    text = user_text or ""
    hit = [c for c in cities if c and c in text]
    types = [t for t in ("校招", "社招", "实习") if t in text]
    return {"cities": hit, "types": types}


def filter_pool(pool: list[tuple[Job, dict]], filters: dict) -> list[tuple[Job, dict]]:
    """按抽到的条件过滤；没抽到任何条件时原样返回。"""
    cities = filters.get("cities") or []
    types = filters.get("types") or []
    if not cities and not types:
        return pool
    out = []
    for job, match in pool:
        if cities and not any(c in (job.location or "") for c in cities):
            continue
        if types and not any(t in (job.recruit_type or "") for t in types):
            continue
        out.append((job, match))
    return out


def build_context(jobs: list[tuple[Job, dict]], header: str = "") -> str:
    lines = []
    for job, match in jobs[:8]:
        reasons = "；".join(
            f"{r['condition']}={r['status']}" + (f"（{r['evidence']}）" if r.get("evidence") else "")
            for r in match.get("reasons", [])
            if r["status"] in ("FAIL", "UNKNOWN") and not r.get("soft")
        )
        data_label = "演示模拟" if job.source_policy_class == "demo" else "真实"
        lines.append(
            f"- [{match['verdict']}] {job.title} | {job.company or '单位未知'} | {job.location or '地点未知'} | "
            f"学历:{job.education or '未明确'} | 类型:{job.recruit_type or '未明确'} | "
            f"专业:{job.major_requirement or '未明确'} | 截止:{job.deadline or job.deadline_kind or '未标注'} | "
            f"数据:{data_label} | 链接:{job.source_url or '无'}"
            + (f" | 关键判定:{reasons}" if reasons else "")
        )
    return "\n".join(([header] if header else []) + lines) if lines else (header or "（暂无岗位数据）")


def build_messages(profile: Profile | None, matched_jobs: list[tuple[Job, dict]], history: list[dict], user_text: str, context_header: str = "") -> list[dict]:
    system = (
        SYSTEM_PROMPT
        + f"\n\n【求职者档案】\n{_profile_text(profile)}"
        + f"\n\n【当前岗位数据（含系统预判）】\n{build_context(matched_jobs, context_header)}"
    )
    messages = [{"role": "system", "content": system}]
    messages.extend(history)
    messages.append({"role": "user", "content": user_text})
    return messages


def pick_recommendations(user_text: str, matched_jobs: list[tuple[Job, dict]], limit: int = 3) -> list[tuple[Job, dict]]:
    """优先关键词命中，其次按判定优先级 + 截止时间排序。"""
    keywords = [w for w in ("上海", "杭州", "北京", "广州", "深圳", "运营", "法务", "财务", "技术", "实习", "校招") if w in user_text]
    pool = matched_jobs
    if keywords:
        hits = [
            (job, match) for job, match in pool
            if any(k in (job.title or "") + (job.company or "") + (job.location or "") + (job.major_requirement or "") for k in keywords)
        ]
        if hits:
            pool = hits
    return sorted(pool, key=lambda x: (VERDICT_ORDER.get(x[1]["verdict"], 3), x[0].deadline or date.max))[:limit]


def fallback_reply(profile: Profile | None, matched_jobs: list[tuple[Job, dict]], user_text: str) -> str:
    """模型不可用时的确定性回复（保证演示可用）。"""
    eligible = [j for j, m in matched_jobs if m["verdict"] == "ELIGIBLE"]
    uncertain = [j for j, m in matched_jobs if m["verdict"] == "UNCERTAIN"]
    lines = [f"我按你的档案（{_profile_text(profile)}）核对了现有岗位。"]
    if eligible:
        lines.append(f"目前有 {len(eligible)} 个岗位判定为「可报名」：")
        for job, match in [(j, m) for j, m in matched_jobs if m["verdict"] == "ELIGIBLE"][:2]:
            basis = next((r["evidence"] for r in match["reasons"] if r["status"] == "PASS" and not r.get("soft")), "")
            lines.append(f"· {job.title}（{job.company or '单位未知'}，{job.location or '地点未知'}）——依据：{basis}")
    if uncertain:
        lines.append(f"另有 {len(uncertain)} 个岗位信息不足，判定为「需确认」，需要你补充信息或查看原文。")
    if not eligible and not uncertain:
        lines.append("当前岗位里没有明确符合条件的，建议补充专业/学历信息，或换一个城市方向看看。")
    if any(j.source_policy_class == "demo" for j, _ in matched_jobs if _["verdict"] in ("ELIGIBLE", "UNCERTAIN")):
        lines.append("注：带「演示数据」标记的岗位为模拟数据，仅用于展示匹配逻辑，不是职点迷津真实岗位。")
    lines.append("以上结论都来自岗位公开摘要，投递前请以职点迷津原文公告为准。")
    return "\n".join(lines)


def sse(event: str, data: object) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
