from io import BytesIO
import zipfile

from composer.bundle import build_zip_bundle
from composer.document_export import export_document_variants
from composer.models import Artifact


def test_bundle_contains_docx_and_pdf_variants() -> None:
    artifacts: dict[str, Artifact] = {}
    variants = export_document_variants(
        base_name="srs",
        markdown_bytes=b"# SRS\n\nContent",
        title="SRS",
    )
    for filename, (data, content_type) in variants.items():
        artifacts[filename] = Artifact(
            name=filename,
            content_type=content_type,
            data=data,
        )

    manifest_bytes = b'{"ok": true}'
    bundle = build_zip_bundle(
        artifacts=artifacts,
        manifest_bytes=manifest_bytes,
    )

    with zipfile.ZipFile(BytesIO(bundle), "r") as zf:
        names = set(zf.namelist())

    assert "srs.md" in names
    assert "srs.docx" in names
    assert "srs.pdf" in names
    assert "manifest.json" in names
