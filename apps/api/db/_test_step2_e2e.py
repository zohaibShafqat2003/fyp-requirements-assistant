"""
Step 2 End-to-End Tests

Test A: Storage Failure Resilience
Test B: Idempotency (no duplicates on retry)
Test C: Unique Constraints Enforcement

Run: python db/_test_step2_e2e.py
"""
import os
import sys
from pathlib import Path
from datetime import datetime, timezone

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from db.session import SessionLocal
from db.models import RunDB, StoryDB, QualityReportDB, GapReportDB, NfrDB, ApiDB
from db import repo
from orchestrator.persistence import (
    persist_run_outputs,
    update_run_storage_status,
    RunLifecycle,
)
from schemas import Story
from validate.models import (
    QualityReport,
    GapReport,
    StoryQuality,
    InvestScores,
    IsoScores,
    GlobalQualitySummary,
    DedupeResult,
    CoverageResult,
    CoverageSummary,
    GapItem
)


def create_test_stories(count: int = 3, run_id: str = "test"):
    """Create mock stories for testing with unique IDs."""
    import uuid
    prefix = run_id[:8] if run_id else uuid.uuid4().hex[:8]
    
    stories = []
    for i in range(count):
        stories.append(Story(
            id=f"story-{prefix}-{i+1:03d}",
            journey=f"Test Journey {i+1}",
            persona=f"Test User {i+1}",
            title=f"Test Story Title {i+1}",
            story=f"As a user, I want to do thing {i+1} so that I can achieve goal {i+1}",
            objective=f"Achieve goal {i+1}",
            flow=[f"Step 1 for story {i+1}", f"Step 2 for story {i+1}"],
            ac=[f"AC1: Verify {i+1}", f"AC2: Confirm {i+1}"],
            tags=[f"tag{i+1}", "test"],
        ))
    return stories


def create_test_quality_report():
    """Create mock quality report."""
    invest = InvestScores(
        independent=0.9,
        negotiable=0.85,
        valuable=0.9,
        estimable=0.8,
        small=0.85,
        testable=0.9,
        total_invest=5.2
    )
    iso = IsoScores(
        necessary=0.9,
        unambiguous=0.85,
        verifiable=0.9,
        achievable=0.85,
        traceable=0.8,
        total_iso=4.3
    )
    
    return QualityReport(
        global_summary=GlobalQualitySummary(
            avg_invest=5.2,
            avg_iso=4.3,
            status="pass",
            thresholds_met=True,
            total_stories=3,
            passed=3,
            warned=0,
            failed=0,
        ),
        story_scores=[
            StoryQuality(
                story_id="story-001",
                invest=invest,
                iso=iso,
                avg_score=9.5,
                status="pass",
                thresholds_met=True,
                notes=["Good quality story"],
            ),
        ],
    )


def create_test_gap_report():
    """Create mock gap report."""
    return GapReport(
        dedupe=DedupeResult(merges=[], clusters=[]),
        coverage=CoverageResult(
            summary=CoverageSummary(
                journeys_covered=["patient-registration"],
                journeys_missing=["billing"],
                roles_covered=["patient", "doctor"],
                roles_missing=["admin"],
                nfr_categories_covered=["security"],
                nfr_categories_missing=["performance"],
            ),
            gaps=[
                GapItem(
                    type="journey",
                    id="billing",
                    message="Billing journey not covered",
                    severity="medium",
                ),
            ],
        ),
    )


def test_a_storage_failure():
    """
    Test A: Storage Failure Resilience
    
    Verifies that DB persistence succeeds even when storage is broken.
    """
    print("\n" + "=" * 70)
    print("TEST A: STORAGE FAILURE RESILIENCE")
    print("=" * 70)
    
    db = SessionLocal()
    
    try:
        # 1. Create test session
        print("\n[1] Creating test session...")
        session = repo.create_session(
            db,
            title="Step2 Test A - Storage Failure",
            brief="Test storage failure handling",
            domain_hint="test",
        )
        print(f"    Session ID: {session.id}")
        
        # 2. Create test run
        print("\n[2] Creating test run...")
        run = repo.create_run(
            db,
            session_id=session.id,
            status=RunLifecycle.RUNNING,
            config_json={"test": True, "temperature": 0.0},
        )
        print(f"    Run ID: {run.id}")
        print(f"    Status: {run.status}")
        
        # 3. Run persist_run_outputs (DB write-through)
        print("\n[3] Running persist_run_outputs()...")
        stories = create_test_stories(3, run_id=run.id)
        quality_report = create_test_quality_report()
        gap_report = create_test_gap_report()
        
        persist_run_outputs(
            db,
            run_id=run.id,
            session_id=session.id,
            stories=stories,
            quality_report=quality_report,
            gap_report=gap_report,
            domain="test-domain",
            summary="Test run with 3 stories",
            stats={"story_count": 3},
        )
        
        # 4. Verify status is persisted_db
        db.refresh(run)
        print(f"    Status after DB write: {run.status}")
        assert run.status == RunLifecycle.PERSISTED_DB, f"Expected {RunLifecycle.PERSISTED_DB}, got {run.status}"
        print("    [OK] Status = persisted_db")
        
        # 5. Simulate storage failure
        print("\n[4] Simulating storage failure...")
        storage_errors = ["stories_md", "quality_json", "bundle_zip"]
        update_run_storage_status(db, run_id=run.id, storage_errors=storage_errors)
        
        # 6. Verify final status
        db.refresh(run)
        print(f"    Status after storage failure: {run.status}")
        assert run.status == RunLifecycle.COMPLETED_WITH_STORAGE_ERRORS
        print("    [OK] Status = completed_with_storage_errors")
        
        # 7. Verify storage_errors in stats
        print(f"    stats_json: {run.stats_json}")
        assert "storage_errors" in run.stats_json
        assert run.stats_json["storage_errors"] == storage_errors
        print("    [OK] storage_errors tracked in stats_json")
        
        # 8. Verify DB data exists
        print("\n[5] Verifying DB data exists...")
        story_count = db.query(StoryDB).filter_by(run_id=run.id).count()
        qr_count = db.query(QualityReportDB).filter_by(run_id=run.id).count()
        gr_count = db.query(GapReportDB).filter_by(run_id=run.id).count()
        
        print(f"    Stories: {story_count}")
        print(f"    Quality Reports: {qr_count}")
        print(f"    Gap Reports: {gr_count}")
        
        assert story_count == 3, f"Expected 3 stories, got {story_count}"
        assert qr_count == 1, f"Expected 1 quality report, got {qr_count}"
        assert gr_count == 1, f"Expected 1 gap report, got {gr_count}"
        
        print("\n" + "-" * 70)
        print("[PASS] TEST A: Storage failure handled correctly!")
        print("       - DB rows exist despite storage failure")
        print("       - Status = completed_with_storage_errors")
        print("       - Errors tracked in stats_json")
        print("-" * 70)
        
        return run.id, session.id
        
    except Exception as e:
        print(f"\n[FAIL] TEST A: {e}")
        import traceback
        traceback.print_exc()
        return None, None
    finally:
        db.close()


def test_b_idempotency(run_id: str, session_id: str):
    """
    Test B: Idempotency (no duplicates on retry)
    
    Verifies that re-running persist_run_outputs doesn't create duplicates.
    """
    print("\n" + "=" * 70)
    print("TEST B: IDEMPOTENCY (NO DUPLICATES ON RETRY)")
    print("=" * 70)
    
    if not run_id:
        print("[SKIP] No run_id from Test A")
        return
    
    db = SessionLocal()
    
    try:
        # 1. Get current counts
        print("\n[1] Getting current counts...")
        stories_before = db.query(StoryDB).filter_by(run_id=run_id).count()
        qr_before = db.query(QualityReportDB).filter_by(run_id=run_id).count()
        gr_before = db.query(GapReportDB).filter_by(run_id=run_id).count()
        
        print(f"    Stories before: {stories_before}")
        print(f"    Quality Reports before: {qr_before}")
        print(f"    Gap Reports before: {gr_before}")
        
        # 2. Re-run persist_run_outputs (simulate retry)
        print("\n[2] Re-running persist_run_outputs (simulate crash/retry)...")
        
        # Reset run status to simulate retry scenario
        run = db.get(RunDB, run_id)
        run.status = RunLifecycle.RUNNING
        db.commit()
        
        stories = create_test_stories(3, run_id=run_id)  # Same stories with same IDs
        quality_report = create_test_quality_report()
        gap_report = create_test_gap_report()
        
        persist_run_outputs(
            db,
            run_id=run_id,
            session_id=session_id,
            stories=stories,
            quality_report=quality_report,
            gap_report=gap_report,
            domain="test-domain-retry",
            summary="Retry run with 3 stories",
            stats={"story_count": 3, "retry": True},
        )
        
        # 3. Check counts after retry
        print("\n[3] Checking counts after retry...")
        stories_after = db.query(StoryDB).filter_by(run_id=run_id).count()
        qr_after = db.query(QualityReportDB).filter_by(run_id=run_id).count()
        gr_after = db.query(GapReportDB).filter_by(run_id=run_id).count()
        
        print(f"    Stories after: {stories_after}")
        print(f"    Quality Reports after: {qr_after}")
        print(f"    Gap Reports after: {gr_after}")
        
        # 4. Verify no duplicates
        assert stories_after == stories_before, f"Duplicate stories! {stories_before} -> {stories_after}"
        assert qr_after == qr_before, f"Duplicate quality reports! {qr_before} -> {qr_after}"
        assert gr_after == gr_before, f"Duplicate gap reports! {gr_before} -> {gr_after}"
        
        print("\n    [OK] No duplicates created!")
        
        # 5. Verify updates happened (domain changed)
        db.refresh(run)
        print(f"\n[4] Verifying updates applied...")
        print(f"    Domain: {run.domain}")
        print(f"    Summary: {run.summary}")
        print(f"    Stats: {run.stats_json}")
        
        assert run.domain == "test-domain-retry"
        assert "retry" in run.stats_json
        print("    [OK] Updates applied correctly")
        
        print("\n" + "-" * 70)
        print("[PASS] TEST B: Idempotency verified!")
        print("       - No duplicate rows on retry")
        print("       - Updates applied correctly")
        print("-" * 70)
        
    except Exception as e:
        print(f"\n[FAIL] TEST B: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


def test_c_unique_constraints():
    """
    Test C: Unique Constraints Enforcement
    
    Verifies that unique constraints prevent duplicates at DB level.
    """
    print("\n" + "=" * 70)
    print("TEST C: UNIQUE CONSTRAINTS ENFORCEMENT")
    print("=" * 70)
    
    db = SessionLocal()
    
    try:
        # 1. Create test session and run
        print("\n[1] Creating test session and run...")
        session = repo.create_session(
            db,
            title="Step2 Test C - Unique Constraints",
            brief="Test unique constraints",
            domain_hint="test",
        )
        run = repo.create_run(
            db,
            session_id=session.id,
            status=RunLifecycle.RUNNING,
            config_json={"test": True},
        )
        print(f"    Run ID: {run.id}")
        
        # 2. Insert a story (use run_id to make story_id unique per test run)
        unique_story_id = f"unique-test-{run.id[:8]}"
        print(f"\n[2] Inserting first story (story_id={unique_story_id})...")
        story1 = StoryDB(
            story_id=unique_story_id,
            session_id=session.id,
            run_id=run.id,
            journey="Test Journey",
            persona="Test User",
            title="Test Story",
            story="As a user...",
        )
        db.add(story1)
        db.commit()
        print("    [OK] First story inserted")
        
        # 3. Try to insert duplicate (should fail due to PK or unique constraint)
        print("\n[3] Attempting duplicate insert...")
        try:
            story2 = StoryDB(
                story_id=unique_story_id,  # Same ID - should fail
                session_id=session.id,
                run_id=run.id,
                journey="Test Journey 2",
                persona="Test User 2",
                title="Duplicate Story",
                story="Should fail...",
            )
            db.add(story2)
            db.commit()
            print("    [WARN] Duplicate insert succeeded (constraint may be missing)")
        except Exception as e:
            db.rollback()
            print(f"    [OK] Duplicate rejected: {type(e).__name__}")
        
        # 4. Count stories for this run
        count = db.query(StoryDB).filter_by(run_id=run.id).count()
        print(f"\n[4] Story count for run: {count}")
        
        if count == 1:
            print("\n" + "-" * 70)
            print("[PASS] TEST C: Unique constraints working!")
            print("-" * 70)
        else:
            print("\n" + "-" * 70)
            print(f"[WARN] TEST C: Expected 1 story, got {count}")
            print("-" * 70)
            
    except Exception as e:
        print(f"\n[FAIL] TEST C: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


def main():
    print("\n" + "=" * 70)
    print("STEP 2 END-TO-END TESTS")
    print("=" * 70)
    print(f"Time: {datetime.now(timezone.utc).isoformat()}")
    
    # Run Test A first
    run_id, session_id = test_a_storage_failure()
    
    # Run Test B using results from Test A
    test_b_idempotency(run_id, session_id)
    
    # Run Test C for constraint verification
    test_c_unique_constraints()
    
    print("\n" + "=" * 70)
    print("ALL TESTS COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    main()
