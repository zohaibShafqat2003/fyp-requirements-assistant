from composer.document_export import (
    DOCX_CONTENT_TYPE,
    MD_CONTENT_TYPE,
    PDF_CONTENT_TYPE,
    export_document_variants,
    markdown_to_docx,
    markdown_to_pdf,
)


def test_markdown_to_docx_generates_non_empty_docx() -> None:
    md = b"# Test Document\n\n## Section\n\n- Item one\n- Item two\n"
    data = markdown_to_docx(md, title="Test Document")
    assert isinstance(data, bytes)
    assert len(data) > 1000
    assert data[:2] == b"PK"


def test_markdown_to_pdf_generates_non_empty_pdf() -> None:
    md = b"# Test Document\n\n## Section\n\n- Item one\n- Item two\n"
    data = markdown_to_pdf(md, title="Test Document")
    assert isinstance(data, bytes)
    assert len(data) > 1000
    assert data[:4] == b"%PDF"


def test_export_document_variants_returns_md_docx_pdf() -> None:
    md = b"# Test Document\n\nContent."
    variants = export_document_variants(
        base_name="test",
        markdown_bytes=md,
        title="Test Document",
    )
    assert "test.md" in variants
    assert "test.docx" in variants
    assert "test.pdf" in variants

    assert variants["test.md"][0] == md
    assert variants["test.md"][1] == MD_CONTENT_TYPE
    assert variants["test.docx"][0][:2] == b"PK"
    assert variants["test.docx"][1] == DOCX_CONTENT_TYPE
    assert variants["test.pdf"][0][:4] == b"%PDF"
    assert variants["test.pdf"][1] == PDF_CONTENT_TYPE
