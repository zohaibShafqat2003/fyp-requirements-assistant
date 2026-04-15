# Sprint 3 Retrieval Probes

This folder contains probe fixtures for Sprint 3 Step 4.

- hospital_queries/probes.json: Hospital journey probes.
- cross_domain_queries/probes.json: Finance and ecommerce probes.

Fixture fields:

- id: Stable probe identifier.
- domain: Canonical domain (hospital, finance, ecommerce).
- query: Retrieval probe query.
- expected_journeys: Journeys expected to be represented in top-k hits.
- expected_personas: Personas expected to be represented in top-k hits.
- notes: Human-readable intent.
