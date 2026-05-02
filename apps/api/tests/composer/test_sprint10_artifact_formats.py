from composer.document_export import export_document_variants
from composer.models import Artifact


def test_sprint10_required_document_variants_can_be_added_to_artifacts() -> None:
    artifacts: dict[str, Artifact] = {}
    required_docs = {
        "srs": b"# SRS\n\nContent",
        "stories": b"# Stories\n\nContent",
        "uiux_spec": b"# UIUX Spec\n\nContent",
        "api_spec": b"# API Spec\n\nContent",
        "devplan_spec": b"# DevPlan Spec\n\nContent",
        "leaddev_engineering_spec": b"# LeadDev Engineering Spec\n\nContent",
    }

    for base_name, md in required_docs.items():
        variants = export_document_variants(
            base_name=base_name,
            markdown_bytes=md,
            title=base_name.replace("_", " ").title(),
        )
        for filename, (data, content_type) in variants.items():
            artifacts[filename] = Artifact(
                name=filename,
                content_type=content_type,
                data=data,
            )

    expected = [
        "srs.md",
        "srs.docx",
        "srs.pdf",
        "stories.md",
        "stories.docx",
        "stories.pdf",
        "uiux_spec.md",
        "uiux_spec.docx",
        "uiux_spec.pdf",
        "api_spec.md",
        "api_spec.docx",
        "api_spec.pdf",
        "devplan_spec.md",
        "devplan_spec.docx",
        "devplan_spec.pdf",
        "leaddev_engineering_spec.md",
        "leaddev_engineering_spec.docx",
        "leaddev_engineering_spec.pdf",
    ]

    for name in expected:
        assert name in artifacts
        assert len(artifacts[name].data) > 0

    assert artifacts["srs.docx"].content_type.endswith("document")
    assert artifacts["srs.pdf"].content_type == "application/pdf"
