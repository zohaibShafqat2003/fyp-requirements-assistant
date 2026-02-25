from __future__ import annotations


def test_phase9_manifest_schema_includes_required_provenance_fields():
    from orchestrator.bundle_manifest import build_manifest_json, parse_manifest_json

    meta = {
        "session_id": "sess-1",
        "run_id": "run-1",
        "bundle_version": 1,
        "domain": "hospital",
        "summary": "test",
        "timezone": "UTC",
        "fingerprints": {
            "config_fingerprint": "a" * 64,
            "rules_version": "b" * 64,
            "prompts_hash": "c" * 64,
        },
        "maf": {"best_effort": False, "run_warnings": []},
        "rag_manifest_hash": "d" * 64,
        "workflow_version": "e" * 64,
        "prompts_version": "f" * 64,
        "rules_version": "b" * 64,
        "run_config": {"seed": 42, "temperature": 0.0, "model_id": "m"},
    }

    files = [
        {
            "name": "stories.json",
            "kind": "stories_json",
            "storage_key": "runs/run-1/stories.json",
            "content_type": "application/json",
            "bytes": 10,
            "sha256": "1" * 64,
        }
    ]

    raw = build_manifest_json(meta, files)
    manifest = parse_manifest_json(raw)

    assert manifest.get("schema_version") == "bundle-manifest/v2"
    assert manifest.get("rag_manifest_hash") == "d" * 64
    assert manifest.get("workflow_version") == "e" * 64
    assert manifest.get("prompts_version") == "f" * 64
    assert manifest.get("rules_version") == "b" * 64
    assert isinstance(manifest.get("run_config"), dict)
    assert manifest["run_config"].get("seed") == 42


def test_phase9_checksums_txt_is_sorted_and_includes_all_passed_files():
    from orchestrator.bundle_manifest import build_checksums_txt

    files = [
        {"name": "b.json", "sha256": "b" * 64},
        {"name": "a.json", "sha256": "a" * 64},
        {"name": "manifest.json", "sha256": "c" * 64},
    ]

    txt = build_checksums_txt(files).decode("utf-8")
    lines = [ln for ln in txt.splitlines() if ln.strip()]

    assert lines == sorted(lines)
    assert any(ln.endswith("  a.json") for ln in lines)
    assert any(ln.endswith("  b.json") for ln in lines)
    assert any(ln.endswith("  manifest.json") for ln in lines)
