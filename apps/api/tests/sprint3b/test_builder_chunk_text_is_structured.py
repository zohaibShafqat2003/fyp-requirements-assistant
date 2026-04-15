import json


def test_builder_chunk_text_is_structured_and_rich(tmp_path):
    from rag.builder import load_stories_as_chunks
    from rag.glossary import load_domain_glossary

    story = {
        "schema_version": "story-corpus/v2",
        "id": "US-C2-2660",
        "domain": "hospital",
        "journey": "opd_consultation",
        "persona": "Nurse",
        "title": "Medical Record Viewing to Reduce Errors",
        "summary": "Reduce errors through accurate record access.",
        "story_text": "As a nurse, I want to view medical records accurately so that clinical errors are reduced.",
        "body": "As a nurse, I want to view medical records accurately so that clinical errors are reduced.",
        "business_objective": "Reduce errors through accurate record access.",
        "business_object": "patient record",
        "module": "records",
        "capability_group": "clinical",
        "process_flow": [
            "1) Nurse requests records.",
            "2) System authorizes access.",
            "3) Records are displayed.",
        ],
        "acceptance_criteria": [
            "Records are accurate.",
            "Access is logged.",
            "Unauthorized access is blocked.",
        ],
        "tags": ["records", "errors", "nurse"],
        "source": "C2_P1",
        "doc_kind": "user_story",
        "keywords": ["approval", "record"],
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

    assert "TITLE:" in text
    assert "ROLE:" in text
    assert "ROLE_SIGNAL:" in text
    assert "JOURNEY:" in text
    assert "JOURNEY_SIGNAL:" in text
    assert "OBJECTIVE:" in text
    assert "SUMMARY:" in text
    assert "STORY:" in text
    assert "PROCESS FLOW:" in text
    assert "ACCEPTANCE CRITERIA:" in text
    assert "KEYWORDS:" in text
    assert "TAGS:" in text
    assert "DOC_KIND:" in text

    assert "Nurse | Nurse" in text
    assert "opd_consultation | opd_consultation" in text
    assert "Records are accurate. | Access is logged. | Unauthorized access is blocked." in text
    assert "1) Nurse requests records. | 2) System authorizes access. | 3) Records are displayed." in text
