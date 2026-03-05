# Domain Alias Registry

This document tracks every place in the codebase that maps a **DDA-level canonical domain name**
(what the intake wizard and DDA produce) to an **internal resource name** (what the RAG index and
ontology files are actually named on disk).

Update this file **first** whenever you add a new domain so that all three locations are kept in
sync.

---

## Why aliases are needed

The DDA outputs product-level domain names like `"healthcare"` or `"finance"`.  
The physical resources (RAG index folders, ontology YAML files) were built with shorter names like
`"hospital"` or `"ecommerce"`.  
Until the resources are rebuilt under the canonical names, a mapping layer in each loader resolves
the mismatch at runtime without crashing.

---

## Current alias tables

### 1. RAG Index Loader — `apps/api/rag/index.py`

Located inside `RagIndexLoader.search()`.

```python
_DOMAIN_ALIASES: dict[str, str] = {
    "healthcare":        "hospital",
    "health":            "hospital",
    "hospital_management": "hospital",
    "finance":           "hospital",   # fallback — no finance RAG index built yet
    "ecommerce":         "hospital",   # fallback — no ecommerce RAG index built yet
    "e-commerce":        "hospital",
    "generic":           "hospital",
}
```

**What it does:** Before searching the RAG index, incoming `domain` values that do not match a
built index are remapped.  If the remapped name is still unknown, `ValueError: Unknown domain` is
raised.

---

### 2. Ontology Loader — `apps/api/dda/loaders.py`

Located inside `load_ontology()`, runs before building the YAML file path.

```python
_ONTOLOGY_ALIASES: dict[str, str] = {
    "healthcare":   "hospital",
    "health":       "hospital",
    "hospitalmgmt": "hospital",
    "finance":      "hospital",   # fallback — no finance ontology built yet
    "ecommerce":    "ecommerce",
    "ecom":         "ecommerce",
}
```

**What it does:** Resolves the `domain` argument to a file-system-safe name.  
File path pattern: `apps/api/dda/ontology/<resolved_name>-v<version>.yaml`.

---

## Domain → resource mapping table

| DDA canonical name | RAG index folder | Ontology file | Notes |
|--------------------|-----------------|---------------|-------|
| `hospital` | `hospital/` | `hospital-v1.yaml` | Primary built domain |
| `healthcare` | → `hospital/` | → `hospital-v1.yaml` | Alias for hospital |
| `health` | → `hospital/` | → `hospital-v1.yaml` | Alias for hospital |
| `hospital_management` | → `hospital/` | → `hospital-v1.yaml` | Alias for hospital |
| `ecommerce` | `ecommerce/` *(not built)* | `ecommerce-v1.yaml` | Ontology exists, RAG fallback to hospital |
| `e-commerce` | → `hospital/` *(fallback)* | → `ecommerce-v1.yaml` | Dashes stripped to `ecommerce` |
| `school` | `school/` *(not built)* | `school-v1.yaml` | Ontology exists, no RAG index |
| `finance` | → `hospital/` *(fallback)* | → `hospital-v1.yaml` | Not built yet |
| `generic` | → `hospital/` *(fallback)* | → `hospital-v1.yaml` | Not built yet |

---

## How to add a new domain

Follow these steps in order:

### Step 1 — Build the RAG index

```
apps/api/rag/data/<new_domain>/          ← put your source docs here
```

Run the indexer and confirm a folder appears at:
```
apps/api/rag/indices/<new_domain>/1.0.0/<timestamp>/
```

### Step 2 — Create the ontology YAML

Copy `apps/api/dda/ontology/hospital-v1.yaml` as a template and create:
```
apps/api/dda/ontology/<new_domain>-v1.yaml
```

Fill in `domain`, `entities`, `roles`, `verbs`, and `constraints` for the new domain.

### Step 3 — Register in the DDA domain config

Update the DDA domain list so the detector knows about the new domain:
```
apps/api/dda/domains.yaml   (or equivalent config)
```

### Step 4 — Remove fallback aliases

Once the resources are built under the canonical name, **remove** the fallback entries from both
alias tables:

- `apps/api/rag/index.py` → delete entry from `_DOMAIN_ALIASES`
- `apps/api/dda/loaders.py` → delete entry from `_ONTOLOGY_ALIASES`

And update the mapping table in this file accordingly.

### Step 5 — Update this file

Add a row to the mapping table above and note whether RAG + ontology are built or still fallback.

---

## Physical files on disk (current state)

```
apps/api/dda/ontology/
    hospital-v1.yaml      ✅ built
    ecommerce-v1.yaml     ✅ built
    school-v1.yaml        ✅ built

apps/api/rag/indices/
    hospital/             ✅ built (latest: 20260127-223309)
    ecommerce/            ❌ not built
    school/               ❌ not built
```

---

*Last updated: 2026-03-04*
