# 🚀 Sprint 3D — **Final RAG Content Quality & De-duplication Sprint**

You’ve reached the last and most important stage.

👉 Infra, pipeline, metadata — **all working**
👉 Remaining issue — **content quality + semantic duplication**

This sprint will **transform your RAG from “working” → “high-quality intelligent system”**

---

# 🎯 Sprint 3D Objective

## Main Goal

Turn your corpus into:

> **high-signal, non-redundant, role-aware, workflow-specific stories**

---

## Success Criteria (VERY IMPORTANT)

You are DONE when:

* ❌ No dominant story family (e.g., 6× “schedule consultation”)
* ✅ Each retrieved story is unique
* ✅ Each story has clear:

  * role
  * action
  * business object
  * outcome
* ✅ Nodes retrieve **different types of evidence**
* ✅ Generic templates are removed

---

# 🧠 Sprint 3D Strategy (Big Picture)

We fix **3 layers together**:

```text
1. Filter bad stories
2. Enrich good stories
3. Collapse duplicate families
```

---

# 🛠️ PHASE 1 — Detect & Remove Generic Stories

## 🎯 Goal

Remove low-signal garbage early

---

## Step 1 — Create generic detector

### Add in `normalize_stories.py`

```python
def is_generic_story(text: str, title: str) -> bool:
    text = (text or "").lower()
    title = (title or "").lower()

    generic_patterns = [
        "handle patient care",
        "manage health data",
        "process medical information",
        "ensure compliance",
        "improve efficiency",
        "enhance care quality",
        "perform operations",
    ]

    # Weak signal
    if len(text.split()) < 10:
        return True

    # Generic phrases
    if any(p in text for p in generic_patterns):
        return True

    # No clear action verbs
    action_words = ["view", "record", "assign", "verify", "approve", "schedule"]
    if not any(a in text for a in action_words):
        return True

    return False
```

---

## Step 2 — Apply filter

```python
if is_generic_story(c["story_text"], c["title"]):
    c["indexable"] = False
```

---

## 💡 Expected impact

* remove 30–50% weak stories
* drastically reduce repetition

---

# 🛠️ PHASE 2 — Enforce Business Object

## 🎯 Goal

Every story must be **grounded in something real**

---

## Step 3 — Extract business object

```python
def extract_business_object(c):
    text = " ".join([
        c.get("title",""),
        c.get("story_text",""),
        " ".join(c.get("acceptance_criteria") or [])
    ]).lower()

    objects = [
        "patient record",
        "appointment",
        "lab result",
        "insurance claim",
        "invoice",
        "prescription",
        "bed",
        "report",
    ]

    for obj in objects:
        if obj in text:
            return obj

    return ""
```

---

## Step 4 — Enforce it

```python
c["business_object"] = extract_business_object(c)

if not c["business_object"]:
    c["indexable"] = False
```

---

## 💡 Impact

* eliminates vague stories
* improves embedding separation

---

# 🛠️ PHASE 3 — Strengthen Titles

## 🎯 Goal

Titles must differentiate stories

---

## Step 5 — Rewrite rule

```python
def improve_title(c):
    action = extract_action(c)
    obj = c.get("business_object")

    if action and obj:
        return f"{action.capitalize()} {obj}"

    return c["title"]
```

---

## Examples

| Before              | After                  |
| ------------------- | ---------------------- |
| Handle patient care | Record patient vitals  |
| Manage data         | Verify insurance claim |
| Process information | Review lab results     |

---

# 🛠️ PHASE 4 — Family Cap (CRITICAL)

## 🎯 Goal

Stop repetition dominating RAG

---

## Step 6 — Define family key

```python
def family_key(c):
    return (
        c["domain"],
        c["journey"],
        c.get("business_object"),
        normalize_title(c["title"])
    )
```

---

## Step 7 — Cap per family

```python
from collections import defaultdict

family_groups = defaultdict(list)

for row in rows:
    family_groups[family_key(row)].append(row)

final_rows = []

for key, group in family_groups.items():
    # keep best 2–3
    group = sorted(group, key=score_row, reverse=True)
    final_rows.extend(group[:3])
```

---

## 💡 Impact

### BEFORE

* 8 × same story

### AFTER

* 2–3 best variants only

---

# 🛠️ PHASE 5 — Improve Story Content

## 🎯 Goal

Make stories actually useful

---

## Step 8 — Fix generic templates

Replace:

```text
"As a staff member, I want to handle patient care..."
```

With:

```text
"As a nurse, I want to record patient vitals..."
```

---

## Rule

Each story must include:

* specific role
* specific action
* specific object
* specific outcome

---

# 🛠️ PHASE 6 — Strengthen Deduplication

Update:

```bash
dedupe_exact.py
dedupe_near.py
```

---

## Add scoring

```python
def score_row(r):
    return (
        r["completeness_score"],
        len(r.get("acceptance_criteria") or []),
        1 if r["quality_tier"] == "gold" else 0,
        len(r["title"]),
    )
```

---

## Keep best rows

---

# 🛠️ PHASE 7 — Rebuild Pipeline

```text
normalize
→ dedupe_exact
→ dedupe_near
→ family_cap
→ split
→ build
```

---

# 🛠️ PHASE 8 — Verify

## Check `/maf/debug/rag`

### BEFORE

* same stories repeated

### AFTER

* different stories
* different objects
* different journeys

---

# 📊 Expected Final Output

## System node

* mix of flows

## Business node

* user journeys

## UIUX node

* interaction patterns

## LeadDev node

* system logic

## Validate node

* compliance + gaps

---

# 🧠 Final Architecture After Sprint 3D

```text
RAW DATA
   ↓
Filtered + Enriched
   ↓
Deduped + Family Controlled
   ↓
Structured Embeddings
   ↓
High-Quality RAG
```

---

# 🎯 Final Result

After Sprint 3D:

* RAG becomes intelligent
* agents produce meaningful outputs
* downstream debugging reduces massively
