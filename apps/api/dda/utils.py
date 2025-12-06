# apps/api/dda/utils.py
"""
Compatibility alias for loader utilities.

L1-DDA.md refers to `apps/api/dda/utils.py`; internally we use `loaders.py`.
This module simply re-exports the loader functions.
"""

from .loaders import (  # noqa: F401
    BASE_DIR,
    CATALOG_DIR,
    ONTOLOGY_DIR,
    KP_DIR,
    load_domain_catalog,
    load_journeys,
    load_ontology,
    load_kp_index,
    resolve_kp_path,
    load_kp_text,
    list_all_kp_ids,
    list_kp_ids_for_role,
    debug_dump_catalogs,
)

__all__ = [
    "BASE_DIR",
    "CATALOG_DIR",
    "ONTOLOGY_DIR",
    "KP_DIR",
    "load_domain_catalog",
    "load_journeys",
    "load_ontology",
    "load_kp_index",
    "resolve_kp_path",
    "load_kp_text",
    "list_all_kp_ids",
    "list_kp_ids_for_role",
    "debug_dump_catalogs",
]

