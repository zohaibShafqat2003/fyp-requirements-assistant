# -*- coding: utf-8 -*-
"""
L1 DDA Loaders — YAML and Knowledge Pack file loaders.

This module provides cached, deterministic loaders for:
- Domain catalogs
- Journey definitions
- Ontology files
- Knowledge pack indices and content

All loaders use @lru_cache for performance and determinism.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

# Base directory for all DDA resources (catalog, ontology, kp)
BASE_DIR = Path(__file__).resolve().parent
CATALOG_DIR = BASE_DIR / "catalog"
ONTOLOGY_DIR = BASE_DIR / "ontology"
KP_DIR = BASE_DIR / "kp"


def _load_yaml(path: Path) -> Dict[str, Any]:
    """
    Internal helper to load a YAML file into a Python dict.

    Raises:
        ValueError: If the YAML file doesn't contain a mapping object.
        FileNotFoundError: If the file doesn't exist.
    """
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    if not isinstance(data, dict):
        raise ValueError(f"YAML at {path} did not contain a mapping object.")

    return data


# ============================================================
# 1) Domain & Journey Catalog Loaders
# ============================================================


@lru_cache(maxsize=1)
def load_domain_catalog() -> Dict[str, Any]:
    """
    Load the domain catalog (all supported domains and keywords).

    File: apps/api/dda/catalog/domain_catalog.yaml

    Returns:
        Dict containing 'version' and 'domains' list.
    """
    path = CATALOG_DIR / "domain_catalog.yaml"
    return _load_yaml(path)


@lru_cache(maxsize=16)
def load_journeys(domain: str) -> Dict[str, Any]:
    """
    Load the journey catalog for a given domain.

    Naming convention:
      <domain>_journeys.yaml

    Examples:
      domain='hospital'  -> catalog/hospital_journeys.yaml
      domain='school'    -> catalog/school_journeys.yaml
      domain='ecommerce' -> catalog/ecommerce_journeys.yaml

    Args:
        domain: Domain identifier (e.g., 'hospital') or full name (e.g., 'Hospital Management')

    Returns:
        Dict containing 'version', 'domain', and 'journeys' list.

    Raises:
        FileNotFoundError: If the journeys file doesn't exist.
    """
    # Normalize domain name: "Hospital Management" -> "hospital", "E-commerce" -> "ecommerce"
    domain_normalized = domain.lower().split()[0].replace("-", "")
    filename = f"{domain_normalized}_journeys.yaml"
    path = CATALOG_DIR / filename
    return _load_yaml(path)


# ============================================================
# 2) Ontology Loader
# ============================================================


@lru_cache(maxsize=8)
def load_ontology(domain: str, version: int = 1) -> Dict[str, Any]:
    """
    Load the ontology for a given domain and version.

    Naming convention:
      <domain>-v<version>.yaml

    Examples:
      domain='hospital', version=1  -> ontology/hospital-v1.yaml
      domain='school', version=1    -> ontology/school-v1.yaml
      domain='ecommerce', version=1 -> ontology/ecommerce-v1.yaml

    Args:
        domain: Domain identifier (e.g., 'hospital') or full name (e.g., 'Hospital Management')
        version: Ontology version (default: 1)

    Returns:
        Dict containing 'version', 'domain', 'entities', 'roles', 'verbs', 'constraints'.

    Raises:
        FileNotFoundError: If the ontology file doesn't exist.
        ValueError: If the ontology domain doesn't match the requested domain.
    """
    # Map DDA-level canonical names to ontology file names.
    # The DDA uses product names ("healthcare", "finance") while ontology files
    # use shorter folder names ("hospital", "ecommerce").
    _ONTOLOGY_ALIASES: dict[str, str] = {
        "healthcare": "hospital",
        "health":     "hospital",
        "hospitalmgmt": "hospital",
        "finance":    "hospital",   # fallback — no finance ontology built yet
        "ecommerce":  "ecommerce",
        "ecom":       "ecommerce",
    }

    # Normalize domain name: "Hospital Management" -> "hospital", "E-commerce" -> "ecommerce"
    domain_normalized = domain.lower().split()[0].replace("-", "")
    # Apply alias — if the normalized name has no matching file, try the alias
    domain_resolved = _ONTOLOGY_ALIASES.get(domain_normalized, domain_normalized)

    filename = f"{domain_resolved}-v{version}.yaml"
    path = ONTOLOGY_DIR / filename
    data = _load_yaml(path)

    # Validate domain match using normalized comparison against the resolved name.
    actual_domain = str(data.get("domain", "")).lower().split()[0].replace("-", "")
    if actual_domain != domain_resolved:
        raise ValueError(
            f"Ontology domain mismatch in {path}: {actual_domain!r} != {domain_resolved!r}"
        )

    return data


# ============================================================
# 3) Knowledge Pack (KP) Index & Loader
# ============================================================


@lru_cache(maxsize=8)
def load_kp_index(domain: str) -> Dict[str, Any]:
    """
    Load the KP index for a given domain.

    Naming convention:
      <domain>_kp_index.yaml

    Examples:
      domain='hospital'  -> kp/hospital_kp_index.yaml
      domain='school'    -> kp/school_kp_index.yaml
      domain='ecommerce' -> kp/ecommerce_kp_index.yaml

    Args:
        domain: Domain identifier (e.g., 'hospital')

    Returns:
        Dict containing 'version', 'domain', and 'packs' list.

    Raises:
        FileNotFoundError: If the KP index file doesn't exist.
        ValueError: If the KP index domain doesn't match the requested domain.
    """
    filename = f"{domain.lower()}_kp_index.yaml"
    path = KP_DIR / filename
    data = _load_yaml(path)

    expected_domain = domain.lower()
    actual_domain = str(data.get("domain", "")).lower()
    if actual_domain != expected_domain:
        raise ValueError(
            f"KP index domain mismatch in {path}: {actual_domain!r} != {expected_domain!r}"
        )

    return data


def _build_kp_path_map(index: Dict[str, Any]) -> Dict[str, Path]:
    """
    Given the loaded KP index, build a mapping from kp_id -> file Path.

    Args:
        index: Loaded KP index dict.

    Returns:
        Dict mapping kp_id strings to Path objects.
    """
    packs = index.get("packs", []) or []
    kp_map: Dict[str, Path] = {}

    for entry in packs:
        kp_id = entry.get("id")
        rel_path = entry.get("path")
        if not kp_id or not rel_path:
            continue
        kp_map[str(kp_id)] = KP_DIR / rel_path

    return kp_map


@lru_cache(maxsize=32)
def resolve_kp_path(domain: str, kp_id: str) -> Path:
    """
    Resolve a kp_id to an actual file path on disk using the index.

    Args:
        domain: Domain identifier (e.g., 'hospital')
        kp_id: Knowledge pack ID (e.g., 'kp:hospital:roles:patient')

    Returns:
        Path to the knowledge pack markdown file.

    Raises:
        KeyError: If the kp_id is not found in the index.
    """
    index = load_kp_index(domain)
    kp_map = _build_kp_path_map(index)

    try:
        return kp_map[kp_id]
    except KeyError as exc:
        raise KeyError(f"Unknown kp_id={kp_id!r} for domain={domain!r}") from exc


@lru_cache(maxsize=128)
def load_kp_text(domain: str, kp_id: str) -> str:
    """
    Load the raw markdown text of a knowledge pack for a given domain and kp_id.

    Args:
        domain: Domain identifier (e.g., 'hospital')
        kp_id: Knowledge pack ID (e.g., 'kp:hospital:roles:patient')

    Returns:
        Raw markdown content as string.

    Raises:
        KeyError: If the kp_id is not found.
        FileNotFoundError: If the markdown file doesn't exist.
    """
    path = resolve_kp_path(domain, kp_id)
    with path.open("r", encoding="utf-8") as f:
        return f.read()


def list_all_kp_ids(domain: str) -> List[str]:
    """
    Return a list of all KP ids for a domain.

    Args:
        domain: Domain identifier (e.g., 'hospital')

    Returns:
        List of KP ID strings.
    """
    index = load_kp_index(domain)
    packs = index.get("packs", []) or []
    return [str(entry.get("id")) for entry in packs if entry.get("id")]


def list_kp_ids_for_role(domain: str, role: str) -> List[str]:
    """
    Return KP ids that look relevant for a given role.

    Naming convention:
      kp:<domain>:roles:<role_slug>

    Examples:
      domain='hospital', role='Patient'  -> kp:hospital:roles:patient
      domain='school',   role='Teacher'  -> kp:school:roles:teacher

    Args:
        domain: Domain identifier (e.g., 'hospital')
        role: Role name (e.g., 'Patient', 'Doctor')

    Returns:
        List of KP IDs matching the role.
    """
    role_slug = role.strip().lower()
    all_ids = list_all_kp_ids(domain)

    result: List[str] = []

    for kp_id in all_ids:
        parts = kp_id.split(":")
        if len(parts) >= 4:
            kp_domain = parts[1].lower()
            kp_kind = parts[2].lower()
            kp_role = parts[3].lower()
            if kp_domain == domain.lower() and kp_kind == "roles" and kp_role == role_slug:
                result.append(kp_id)

    return result


# ============================================================
# 4) Debug / sanity helper (optional)
# ============================================================


def debug_dump_catalogs(domains: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    Optional helper to quickly inspect what the loaders can see.

    If domains is None, it will use all domains from domain_catalog.yaml.

    Args:
        domains: Optional list of domain IDs to inspect. If None, uses all domains.

    Returns:
        Dict containing domain catalog and per-domain data (journeys, ontology, kp_ids).
    """
    domain_catalog = load_domain_catalog()
    catalog_domains = [d.get("id") for d in domain_catalog.get("domains", []) if d.get("id")]

    if domains is None:
        domains = catalog_domains

    result: Dict[str, Any] = {
        "domain_catalog": domain_catalog,
        "domains": {},
    }

    for dom in domains:
        try:
            journeys = load_journeys(dom)
        except Exception as e:  # noqa: BLE001
            journeys = {"error": str(e)}

        try:
            ontology = load_ontology(dom, 1)
        except Exception as e:  # noqa: BLE001
            ontology = {"error": str(e)}

        try:
            kp_ids = list_all_kp_ids(dom)
        except Exception as e:  # noqa: BLE001
            kp_ids = [f"error: {e}"]

        result["domains"][dom] = {
            "journeys": journeys,
            "ontology": ontology,
            "kp_ids": kp_ids,
        }

    return result

