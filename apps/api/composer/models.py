from dataclasses import dataclass
from typing import Dict


@dataclass
class Artifact:
    """
    Single generated artifact (e.g., srs.md, stories.json).
    """
    name: str
    content_type: str
    data: bytes


@dataclass
class BundleArtifacts:
    """
    All artifacts generated for a single run.
    """
    artifacts: Dict[str, Artifact]
