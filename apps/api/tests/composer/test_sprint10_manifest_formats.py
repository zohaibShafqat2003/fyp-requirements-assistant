from orchestrator.bundle_manifest import (
    assert_manifest_checksums_consistent,
    build_checksums_txt,
)


def test_manifest_checksum_consistency_includes_docx_pdf() -> None:
    files = [
        {
            "name": "srs.md",
            "kind": "srs_md",
            "storage_key": "exports/run/srs.md",
            "content_type": "text/markdown; charset=utf-8",
            "bytes": 10,
            "sha256": "a" * 64,
        },
        {
            "name": "srs.docx",
            "kind": "srs_docx",
            "storage_key": "exports/run/srs.docx",
            "content_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "bytes": 20,
            "sha256": "b" * 64,
        },
        {
            "name": "srs.pdf",
            "kind": "srs_pdf",
            "storage_key": "exports/run/srs.pdf",
            "content_type": "application/pdf",
            "bytes": 30,
            "sha256": "c" * 64,
        },
        {
            "name": "checksums.txt",
            "kind": "checksums_txt",
            "storage_key": "exports/run/checksums.txt",
            "content_type": "text/plain",
            "bytes": 0,
            "sha256": "",
            "self_excluded": True,
        },
    ]

    checksums = build_checksums_txt(files).decode("utf-8")
    manifest = {"files": files}
    assert_manifest_checksums_consistent(manifest, checksums)
