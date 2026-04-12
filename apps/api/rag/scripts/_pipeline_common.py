from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Iterable

CANONICAL_DOMAINS = {"hospital", "finance", "ecommerce"}
DOMAIN_ALIASES = {
    "healthcare": "hospital",
    "e-commerce": "ecommerce",
}

REQUIRED_FIELDS = [
    "id",
    "domain",
    "journey",
    "persona",
    "title",
    "body",
    "acceptance_criteria",
]

GENERIC_PERSONAS = {
    "",
    "user",
    "users",
    "end user",
    "end-user",
    "customer",
    "someone",
    "person",
}

PERSONA_ALLOWLIST: dict[str, set[str]] = {
    "hospital": {
        "patient",
        "doctor",
        "nurse",
        "caregiver",
        "medical staff",
        "healthcare provider",
        "admin",
        "receptionist",
        "pharmacist",
    },
    "finance": {
        "customer",
        "bank customer",
        "account holder",
        "investor",
        "financial advisor",
        "analyst",
        "accountant",
        "auditor",
        "manager",
        "trader",
        "loan officer",
        "compliance officer",
        "admin",
    },
    "ecommerce": {
        "shopper",
        "customer",
        "buyer",
        "vendor",
        "store owner",
        "seller",
        "merchant",
        "support",
        "warehouse staff",
        "delivery agent",
        "admin",
    },
}

STOPWORDS = {
    "a",
    "an",
    "the",
    "and",
    "or",
    "to",
    "of",
    "for",
    "in",
    "on",
    "with",
    "my",
    "i",
    "want",
    "so",
    "that",
    "can",
}


def project_root() -> Path:
    return Path(__file__).resolve().parents[4]


def rag_data_root() -> Path:
    return Path(__file__).resolve().parents[1] / "data"


def normalized_root() -> Path:
    return rag_data_root() / "normalized"


def raw_root() -> Path:
    return rag_data_root() / "raw"


def ensure_dirs() -> None:
    for p in [
        rag_data_root(),
        raw_root(),
        normalized_root(),
        rag_data_root() / "hospital",
        rag_data_root() / "finance",
        rag_data_root() / "ecommerce",
    ]:
        p.mkdir(parents=True, exist_ok=True)


def resolve_raw_input(explicit: str | None = None) -> Path:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    candidates.extend(
        [
            raw_root() / "stories2000+.jsonl",
            project_root() / "docs" / "rag" / "stories2000+.jsonl",
        ]
    )
    for c in candidates:
        if c.exists():
            return c
    raise FileNotFoundError("Could not find stories2000+.jsonl in expected locations")


def normalize_whitespace(text: str) -> str:
    return " ".join(str(text or "").strip().split())


def normalize_text_det(text: str) -> str:
    text = normalize_whitespace(text).lower()
    text = re.sub(r"\s+", " ", text)
    return text


def canonicalize_domain(value: str | None) -> str | None:
    raw = normalize_text_det(value or "")
    if not raw:
        return None
    resolved = DOMAIN_ALIASES.get(raw, raw)
    if resolved in CANONICAL_DOMAINS:
        return resolved
    return None


def parse_jsonl(path: Path) -> list[tuple[int, dict[str, Any] | None, str | None]]:
    rows: list[tuple[int, dict[str, Any] | None, str | None]] = []
    with path.open("r", encoding="utf-8") as f:
        for i, line in enumerate(f, start=1):
            raw = line.strip()
            if not raw:
                continue
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError as exc:
                rows.append((i, None, f"json_decode_error:{exc.msg}"))
                continue
            if not isinstance(obj, dict):
                rows.append((i, None, "non_object_record"))
                continue
            rows.append((i, obj, None))
    return rows


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            count += 1
    return count


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def make_content_signature(title: str, body: str, acceptance_criteria: list[str]) -> str:
    ac = [normalize_text_det(x) for x in acceptance_criteria if normalize_text_det(x)]
    merged = "||".join([
        normalize_text_det(title),
        normalize_text_det(body),
        "|".join(ac),
    ])
    return sha256_text(merged)


def detect_story_only(record: dict[str, Any]) -> bool:
    story = normalize_whitespace(record.get("story", ""))
    body = normalize_whitespace(record.get("body", ""))
    title = normalize_whitespace(record.get("title", ""))
    persona = normalize_whitespace(record.get("persona", ""))
    has_story_style = "as a" in normalize_text_det(story or body)
    missing_core = not title or not persona or not body
    return bool(has_story_style and missing_core)


def extract_story_parts(text: str) -> tuple[str | None, str | None, str | None]:
    src = normalize_whitespace(text)
    m = re.search(
        r"as\s+a[n]?\s+(?P<persona>[^,]+),\s*i\s+(?:want|need|would\s+like)\s+to\s+(?P<want>.+?)(?:\s+so\s+that\s+(?P<sothat>.+))?$",
        src,
        flags=re.IGNORECASE,
    )
    if not m:
        return None, None, None
    persona = normalize_whitespace(m.group("persona") or "")
    want = normalize_whitespace(m.group("want") or "")
    sothat = normalize_whitespace(m.group("sothat") or "")
    return persona or None, want or None, sothat or None


def synthesize_title(want_clause: str | None) -> str | None:
    if not want_clause:
        return None
    cleaned = normalize_whitespace(want_clause)
    if not cleaned:
        return None
    tokens = [w for w in re.split(r"[^a-zA-Z0-9]+", cleaned) if w]
    if not tokens:
        return None
    return " ".join(tokens[:6]).title()


def normalize_persona(value: str | None) -> str:
    return normalize_whitespace(str(value or "")).lower()


def is_generic_persona(persona: str | None) -> bool:
    p = normalize_persona(persona)
    return p in GENERIC_PERSONAS


def persona_allowed(domain: str, persona: str | None) -> bool:
    p = normalize_persona(persona)
    allow = PERSONA_ALLOWLIST.get(domain, set())
    return p in allow


def ensure_list_of_strings(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [normalize_whitespace(str(x)) for x in value if normalize_whitespace(str(x))]
    if isinstance(value, str):
        v = normalize_whitespace(value)
        return [v] if v else []
    return []


def derive_tags(domain: str, journey: str, title: str, body: str, existing: list[str]) -> list[str]:
    tags = [normalize_text_det(t) for t in existing if normalize_text_det(t)]
    if not tags:
        base = [domain, journey]
        words = [
            w.lower()
            for w in re.split(r"[^a-zA-Z0-9]+", f"{title} {body}")
            if w and w.lower() not in STOPWORDS and len(w) > 2
        ]
        for w in words:
            if w not in base and len(base) < 6:
                base.append(w)
        tags = base
    deduped: list[str] = []
    for t in tags:
        if t not in deduped:
            deduped.append(t)
    return deduped


def completeness_score(record: dict[str, Any]) -> float:
    checks = [
        bool(normalize_whitespace(record.get("id", ""))),
        bool(normalize_whitespace(record.get("domain", ""))),
        bool(normalize_whitespace(record.get("journey", ""))),
        bool(normalize_whitespace(record.get("persona", ""))),
        bool(normalize_whitespace(record.get("title", ""))),
        bool(normalize_whitespace(record.get("body", ""))),
        isinstance(record.get("acceptance_criteria"), list),
        bool(record.get("tags")),
        bool(normalize_whitespace(record.get("source", ""))),
    ]
    return round(sum(1 for c in checks if c) / len(checks), 4)


def is_low_information(record: dict[str, Any]) -> bool:
    body = normalize_text_det(record.get("body", ""))
    ac = ensure_list_of_strings(record.get("acceptance_criteria"))
    if len(body) < 60:
        return True
    low_body_patterns = [
        "improve patient care",
        "save time",
        "reduce errors",
        "compliance requirements are met",
        "system supports workflow",
    ]
    if any(p in body for p in low_body_patterns) and len(body) < 140:
        return True
    if ac and len(set(normalize_text_det(x) for x in ac)) <= 1:
        return True
    return False


def top_templates(records: list[dict[str, Any]], key: str, top_n: int = 10) -> list[dict[str, Any]]:
    counts: dict[str, int] = {}
    for r in records:
        value = r.get(key)
        if isinstance(value, list):
            text = " | ".join(normalize_text_det(x) for x in value if normalize_text_det(x))
        else:
            text = normalize_text_det(str(value or ""))
        if not text:
            continue
        counts[text] = counts.get(text, 0) + 1
    ranked = sorted(counts.items(), key=lambda x: (-x[1], x[0]))[:top_n]
    return [{"template": k, "count": v} for k, v in ranked]
