import json


def test_builder_chunk_text_starts_with_original_and_normalized_title(tmp_path):
    from rag.builder import load_stories_as_chunks
    from rag.glossary import load_domain_glossary

    story = {
        "schema_version": "story-corpus/v2",
        "id": "US-C3C-G-1",
        "domain": "hospital",
        "journey": "approvals_compliance",
        "persona": "Nurse",
        "original_title": "Medical Record Viewing to Reduce Errors",
        "title": "Restrict patient record access by staff role",
        "summary": "Reduce errors through access controls.",
        "story_text": "As a nurse, I want role-based record access.",
        "body": "As a nurse, I want role-based record access.",
        "business_objective": "Reduce errors through access controls.",
        "business_object": "patient record",
        "process_flow": ["Request record", "Authorize access", "Show record"],
        "acceptance_criteria": ["Access is logged"],
        "tags": ["records", "rbac"],
        "source": "C2_P3",
        "doc_kind": "user_story",
        "keywords": ["record", "rbac"],
        "quality_tier": "gold",
        "source_quality": "rich",
        "schema_variant": "canonical",
        "completeness_score": 1.0,
        "indexable": True,
    }

    stories_path = tmp_path / "stories.jsonl"
    stories_path.write_text(json.dumps(story) + "\n", encoding="utf-8")

    glossary = load_domain_glossary("hospital")
    chunks = load_stories_as_chunks(stories_path, "hospital", glossary)

    assert len(chunks) == 1
    text = chunks[0]["text"]

    assert text.startswith("ORIGINAL TITLE:\nMedical Record Viewing to Reduce Errors\n\nNORMALIZED TITLE:\nRestrict patient record access by staff role")
    assert "TITLE:\nRestrict patient record access by staff role" in text
