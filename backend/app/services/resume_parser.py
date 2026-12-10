"""简历文本提取与结构化解析（模型优先，正则兜底）。"""
import re
from datetime import date
from pathlib import Path

from docx import Document
from pypdf import PdfReader

from .llm import complete_json

FIELDS = [
    "name", "gender", "birth_date", "education", "degree", "school", "major",
    "graduation_month", "is_fresh_graduate", "political_status", "hometown",
    "language_level", "target_cities", "expected_industry",
]

SYSTEM_PROMPT = """你是简历解析助手。请只输出 JSON，不要输出任何解释。
JSON 结构：
{
  "parsed": {字段: 值或 null},
  "confidence": {字段: "high" | "mid" | "low"},
  "source_quotes": {字段: "简历中的原文片段"}
}
字段包括：name, gender, birth_date(YYYY-MM), education, degree, school, major,
graduation_month(YYYY-MM), is_fresh_graduate(布尔), political_status, hometown,
language_level, target_cities(数组), expected_industry。
只提取简历中明确出现的信息，没有的填 null，禁止编造。"""


def extract_text(path: str | Path) -> str:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(str(path))
        return "\n".join((page.extract_text() or "") for page in reader.pages).strip()
    if suffix == ".docx":
        doc = Document(str(path))
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text.strip() for cell in row.cells))
        return "\n".join(parts).strip()
    raise ValueError("unsupported file type")


def _find_quote(text: str, value: str | None) -> str | None:
    if not value:
        return None
    for line in text.splitlines():
        if value in line:
            return line.strip()[:160]
    return None


def regex_parse(text: str) -> dict:
    """无模型时的正则兜底。"""
    parsed: dict = {}

    m = re.search(r"姓\s*名[:：]?\s*([一-龥]{2,4})", text)
    if m:
        parsed["name"] = m.group(1)
    else:
        first = next((line.strip() for line in text.splitlines() if line.strip()), "")
        if 2 <= len(first) <= 4 and all("一" <= c <= "鿿" for c in first):
            parsed["name"] = first

    for kw in ("博士", "硕士", "本科", "大专"):
        if kw in text:
            parsed["education"] = kw
            break
    m = re.search(r"([一-龥]{2,12}(?:大学|学院))", text)
    if m:
        parsed["school"] = m.group(1)
    m = re.search(r"专\s*业[:：]?\s*([^\s，,。;；|]{2,24})", text)
    if m:
        parsed["major"] = m.group(1)
    m = re.search(r"(20\d{2})\s*[年./-]\s*(\d{1,2})\s*月?", text)
    if m:
        parsed["graduation_month"] = f"{m.group(1)}-{int(m.group(2)):02d}"
    for kw in ("CET-6", "六级", "CET-4", "四级", "雅思"):
        if kw in text:
            parsed["language_level"] = kw
            break
    for kw in ("中共党员", "党员", "共青团员", "团员", "群众"):
        if kw in text:
            parsed["political_status"] = kw
            break
    m = re.search(r"(?:期望城市|意向城市|求职意向)[:：]?\s*([^\n]{2,40})", text)
    if m:
        raw = m.group(1)
        cities = [c for c in re.split(r"[、,，/\s]+", raw) if 2 <= len(c) <= 4]
        if cities:
            parsed["target_cities"] = cities[:4]
    grad_year = int(parsed["graduation_month"][:4]) if parsed.get("graduation_month") else None
    if "应届" in text or (grad_year and grad_year >= date.today().year):
        parsed["is_fresh_graduate"] = True

    confidence = {}
    for field in FIELDS:
        if parsed.get(field) in (None, "", []):
            confidence[field] = "low"
        elif field in ("graduation_month", "target_cities"):
            confidence[field] = "mid"
        else:
            confidence[field] = "high"
    source_quotes = {f: _find_quote(text, str(parsed.get(f))) for f in parsed}
    source_quotes = {k: v for k, v in source_quotes.items() if v}
    return {"parsed": parsed, "confidence": confidence, "source_quotes": source_quotes}


async def parse_resume(text: str) -> dict:
    result = await complete_json(SYSTEM_PROMPT, text[:12000])
    fallback = regex_parse(text)
    if not isinstance(result, dict) or not isinstance(result.get("parsed"), dict):
        # 模型不可用 / 返回不合法 → 正则兜底，并如实标注来源
        fallback["parser"] = "regex"
        return fallback

    parsed = {f: result["parsed"].get(f) for f in FIELDS}
    # 模型没给的字段用正则兜底
    for field, value in fallback["parsed"].items():
        if parsed.get(field) in (None, "", []):
            parsed[field] = value
    confidence = result.get("confidence") if isinstance(result.get("confidence"), dict) else {}
    for field in FIELDS:
        confidence.setdefault(field, fallback["confidence"].get(field, "mid"))
    # 没有值的字段一律标记为低置信度，避免 UI 误显示“高”
    for field in FIELDS:
        if parsed.get(field) in (None, "", []):
            confidence[field] = "low"
    source_quotes = result.get("source_quotes") if isinstance(result.get("source_quotes"), dict) else {}
    for field, quote in fallback["source_quotes"].items():
        source_quotes.setdefault(field, quote)

    return {"parsed": parsed, "confidence": confidence, "source_quotes": source_quotes, "parser": "llm"}
