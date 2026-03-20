from pathlib import Path
from typing import Dict, List, Tuple
import yaml


DATA_ROOT = Path(__file__).parent / "data"


class DomainGlossary:
    def __init__(self, raw: dict):
        # expects: {"glossary_version": "...", "domains": { "hospital": {...} }}
        self.glossary_version: str = raw.get("glossary_version", "0.0.0")
        self.domains: Dict[str, dict] = raw.get("domains", {})

    def list_domains(self) -> List[str]:
        return list(self.domains.keys())

    def get_domain(self, domain: str) -> dict:
        return self.domains.get(domain, {})

    def get_synonym_map(self, domain: str) -> Dict[str, str]:
        dom = self.get_domain(domain)
        mapping: Dict[str, str] = {}
        for canonical, data in dom.get("canonicals", {}).items():
            for syn in data.get("synonyms", []):
                mapping[syn.lower()] = canonical.lower()
        return mapping

    def get_stop_terms(self, domain: str) -> List[str]:
        dom = self.get_domain(domain)
        return [t.lower() for t in dom.get("stop_terms", [])]


def load_glossary(path: Path) -> DomainGlossary:
    with path.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)
    return DomainGlossary(raw)


def load_hospital_glossary() -> DomainGlossary:
    """Convenience loader for the current hospital-only layout."""
    path = DATA_ROOT / "hospital" / "domain-glossary.yaml"
    return load_glossary(path)


def load_domain_glossary(domain: str) -> DomainGlossary:
    """
    Load glossary for a specific domain.

    Preferred file is data/<domain>/glossary.yaml.
    For hospital, also supports legacy data/hospital/domain-glossary.yaml.
    """
    domain_name = (domain or "").strip().lower()
    if not domain_name:
        raise ValueError("Domain is required to load glossary")

    candidates = [
        DATA_ROOT / domain_name / "glossary.yaml",
    ]

    if domain_name == "hospital":
        candidates.append(DATA_ROOT / "hospital" / "domain-glossary.yaml")

    for path in candidates:
        if path.exists():
            return load_glossary(path)

    raise FileNotFoundError(
        f"Glossary not found for domain '{domain_name}'. Tried: "
        + ", ".join(str(p) for p in candidates)
    )


def get_domain_glossary(domain: str) -> DomainGlossary:
    """Runtime/build helper used by ingest/index paths."""
    return load_domain_glossary(domain)


def normalize_text(
    text: str,
    domain: str,
    glossary: DomainGlossary,
) -> Tuple[str, List[str]]:
    """
    Lowercase + synonym replacement + stop-term removal.
    Returns normalized_text, normalized_terms_used[].
    """
    text = text.lower()
    syn_map = glossary.get_synonym_map(domain)
    stop_terms = set(glossary.get_stop_terms(domain))

    tokens = text.split()
    normalized_terms_used: List[str] = []
    norm_tokens: List[str] = []

    for tok in tokens:
        base = syn_map.get(tok, tok)
        if base in stop_terms:
            continue
        norm_tokens.append(base)
        normalized_terms_used.append(base)

    # keep unique terms while preserving order
    normalized_terms_used = list(dict.fromkeys(normalized_terms_used))
    return " ".join(norm_tokens), normalized_terms_used
