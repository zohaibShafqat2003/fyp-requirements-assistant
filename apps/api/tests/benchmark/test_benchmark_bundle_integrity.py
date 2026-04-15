from __future__ import annotations

from orchestrator.bundle_manifest import assert_manifest_checksums_consistent


def test_benchmark_manifest_and_checksums_are_consistent():
    manifest = {
        "files": [
            {"name": "requirements.csv"},
            {"name": "stories.json"},
            {"name": "manifest.json", "self_excluded": True},
            {"name": "checksums.txt", "self_excluded": True},
        ]
    }

    checksums_txt = "\n".join(
        [
            f"{'a' * 64}  requirements.csv",
            f"{'b' * 64}  stories.json",
            f"{'c' * 64}  manifest.json",
        ]
    )

    # No exception means symmetry and policy checks passed.
    assert_manifest_checksums_consistent(manifest, checksums_txt)
