from __future__ import annotations

from maf.state.state_diff import compute_state_diff_summary


def test_state_diff_reports_only_changed_important_fields():
    before = {
        "domain_pack": {"domain": "school"},
        "stories": [{"id": "story_1"}],
        "iter_no": 0,
        "unchanged": "x",
    }
    after = {
        "domain_pack": {"domain": "school"},
        "stories": [{"id": "story_1"}, {"id": "story_2"}],
        "iter_no": 1,
        "unchanged": "x",
    }

    out = compute_state_diff_summary(before_state=before, after_state=after)

    assert set(out["changed_fields"]) == {"stories", "iter_no"}
    assert out["before"]["iter_no"] == 0
    assert out["after"]["iter_no"] == 1
    assert "domain_pack" not in out["changed_fields"]
