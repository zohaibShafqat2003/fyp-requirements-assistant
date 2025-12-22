"""
Unit tests for L5 Composer bundle manifest and ZIP generation.
Validates manifest structure and ZIP packaging.
"""

from composer.models import Artifact, BundleArtifacts
from composer.bundle import build_manifest, build_zip_bundle
import zipfile
from io import BytesIO


def test_build_manifest_and_zip():
    """Test that manifest and ZIP can be built from artifacts."""
    artifacts = {
        "foo.txt": Artifact(
            name="foo.txt",
            content_type="text/plain",
            data=b"hello world",
        )
    }

    manifest_bytes = build_manifest(
        run_id="run-123",
        domain_id="hospital",
        artifacts=artifacts,
        extra={"story_count": 1},
    )
    
    # Should contain run_id and domain
    assert b"run-123" in manifest_bytes
    assert b"hospital" in manifest_bytes

    zip_bytes = build_zip_bundle(artifacts=artifacts, manifest_bytes=manifest_bytes)
    assert len(zip_bytes) > 0


def test_manifest_contains_artifact_metadata():
    """Test that manifest includes artifact metadata like size and hash."""
    artifacts = {
        "test.json": Artifact(
            name="test.json",
            content_type="application/json",
            data=b'{"key": "value"}',
        )
    }

    manifest_bytes = build_manifest(
        run_id="run-456",
        domain_id="school",
        artifacts=artifacts,
    )

    manifest_text = manifest_bytes.decode("utf-8")
    
    # Should have version
    assert '"version": "v1"' in manifest_text
    
    # Should have artifact name
    assert '"name": "test.json"' in manifest_text
    
    # Should have content type
    assert '"content_type": "application/json"' in manifest_text
    
    # Should have size
    assert '"size_bytes"' in manifest_text
    
    # Should have SHA-256 hash
    assert '"sha256"' in manifest_text


def test_zip_bundle_contains_all_artifacts():
    """Test that ZIP bundle contains all provided artifacts."""
    artifacts = {
        "file1.txt": Artifact(
            name="file1.txt",
            content_type="text/plain",
            data=b"content 1",
        ),
        "file2.md": Artifact(
            name="file2.md",
            content_type="text/markdown",
            data=b"# Header",
        ),
    }

    manifest_bytes = build_manifest(
        run_id="run-789",
        domain_id="ecommerce",
        artifacts=artifacts,
    )

    zip_bytes = build_zip_bundle(artifacts=artifacts, manifest_bytes=manifest_bytes)

    # Read ZIP and verify contents
    with zipfile.ZipFile(BytesIO(zip_bytes), 'r') as zf:
        names = zf.namelist()
        
        # Should contain all artifacts
        assert "file1.txt" in names
        assert "file2.md" in names
        
        # Should contain manifest
        assert "manifest.json" in names
        
        # Verify content
        assert zf.read("file1.txt") == b"content 1"
        assert zf.read("file2.md") == b"# Header"


def test_manifest_extra_metadata():
    """Test that extra metadata is included in manifest."""
    artifacts = {
        "dummy.txt": Artifact(
            name="dummy.txt",
            content_type="text/plain",
            data=b"test",
        )
    }

    manifest_bytes = build_manifest(
        run_id="run-999",
        domain_id="test",
        artifacts=artifacts,
        extra={
            "story_count": 42,
            "custom_field": "custom_value",
        },
    )

    manifest_text = manifest_bytes.decode("utf-8")
    
    # Should have meta section with extra data
    assert '"meta"' in manifest_text
    assert '"story_count": 42' in manifest_text
    assert '"custom_field": "custom_value"' in manifest_text


def test_manifest_deterministic_artifact_order():
    """Test that artifacts are sorted alphabetically in manifest."""
    artifacts = {
        "zebra.txt": Artifact(name="zebra.txt", content_type="text/plain", data=b"z"),
        "apple.txt": Artifact(name="apple.txt", content_type="text/plain", data=b"a"),
        "banana.txt": Artifact(name="banana.txt", content_type="text/plain", data=b"b"),
    }

    manifest_bytes = build_manifest(
        run_id="run-sort",
        domain_id="test",
        artifacts=artifacts,
    )

    manifest_text = manifest_bytes.decode("utf-8")
    
    # Find positions of artifact names in manifest
    apple_pos = manifest_text.find('"apple.txt"')
    banana_pos = manifest_text.find('"banana.txt"')
    zebra_pos = manifest_text.find('"zebra.txt"')
    
    # Should be sorted alphabetically
    assert apple_pos < banana_pos < zebra_pos


def test_empty_artifacts_manifest():
    """Test that manifest can be built with empty artifacts dict."""
    artifacts = {}

    manifest_bytes = build_manifest(
        run_id="run-empty",
        domain_id="test",
        artifacts=artifacts,
    )

    manifest_text = manifest_bytes.decode("utf-8")
    
    # Should still have basic structure
    assert '"version": "v1"' in manifest_text
    assert '"run_id": "run-empty"' in manifest_text
    assert '"artifacts": []' in manifest_text
