"""
Run Statistics Tracking for AIMARES Pipeline

Tracks per-run metrics:
- Timing (total duration, agent times, RAG latency)
- RAG stats (search count, hits)
- Quality summary (avg INVEST, avg ISO, coverage)
- Token estimates
- Storage status

Persisted to runs.stats_json at end of run.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


@dataclass
class RunStats:
    """
    Tracks statistics for a single pipeline run.
    
    Should be created at run start and finalized at run end.
    """
    
    run_id: str
    session_id: str
    
    # Timing
    started_at: float = field(default_factory=time.perf_counter)
    started_at_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    ended_at: Optional[float] = None
    
    # Per-stage timing (agent name -> ms)
    stage_timings: Dict[str, float] = field(default_factory=dict)
    _stage_starts: Dict[str, float] = field(default_factory=dict, repr=False)
    
    # RAG stats
    rag_search_count: int = 0
    rag_search_ms_total: float = 0.0
    rag_hits_total: int = 0
    rag_manifest_hash: Optional[str] = None
    
    # Agent calls
    agents_total_calls: int = 0
    tool_calls_total: int = 0
    
    # Token estimates
    tokens_in_est_total: int = 0
    tokens_out_est_total: int = 0
    
    # Quality summary (updated at L4)
    avg_invest: Optional[float] = None
    avg_iso: Optional[float] = None
    coverage_score: Optional[float] = None
    story_count: int = 0
    
    # Storage
    artifact_count: int = 0
    storage_errors: List[str] = field(default_factory=list)
    
    # Status
    status: str = "running"
    error_message: Optional[str] = None
    
    def start_stage(self, stage_name: str) -> None:
        """Mark the start of a pipeline stage."""
        self._stage_starts[stage_name] = time.perf_counter()
    
    def end_stage(self, stage_name: str) -> float:
        """
        Mark the end of a pipeline stage.
        
        Returns: Duration in milliseconds
        """
        if stage_name not in self._stage_starts:
            return 0.0
        
        duration_ms = (time.perf_counter() - self._stage_starts[stage_name]) * 1000
        self.stage_timings[stage_name] = round(duration_ms, 2)
        del self._stage_starts[stage_name]
        return duration_ms
    
    def record_rag_search(self, duration_ms: float, hit_count: int, manifest_hash: Optional[str] = None) -> None:
        """Record a RAG search operation."""
        self.rag_search_count += 1
        self.rag_search_ms_total += duration_ms
        self.rag_hits_total += hit_count
        if manifest_hash:
            self.rag_manifest_hash = manifest_hash
    
    def record_agent_call(self, tokens_in: int = 0, tokens_out: int = 0) -> None:
        """Record an agent/LLM call."""
        self.agents_total_calls += 1
        self.tokens_in_est_total += tokens_in
        self.tokens_out_est_total += tokens_out
    
    def record_tool_call(self) -> None:
        """Record a tool call."""
        self.tool_calls_total += 1
    
    def record_quality(
        self,
        avg_invest: float,
        avg_iso: float,
        story_count: int,
        coverage_score: Optional[float] = None,
    ) -> None:
        """Record quality metrics from L4."""
        self.avg_invest = avg_invest
        self.avg_iso = avg_iso
        self.story_count = story_count
        self.coverage_score = coverage_score
    
    def record_storage_error(self, error: str) -> None:
        """Record a storage error."""
        self.storage_errors.append(error[:200])
    
    def record_artifact(self) -> None:
        """Record an artifact upload."""
        self.artifact_count += 1
    
    def finalize(self, status: str = "completed", error_message: Optional[str] = None) -> None:
        """Mark the run as complete."""
        self.ended_at = time.perf_counter()
        self.status = status
        if error_message:
            self.error_message = error_message[:500]
    
    @property
    def duration_ms_total(self) -> float:
        """Total run duration in milliseconds."""
        end = self.ended_at or time.perf_counter()
        return round((end - self.started_at) * 1000, 2)
    
    def to_stats_json(self) -> Dict[str, Any]:
        """
        Convert to JSON-serializable dict for runs.stats_json.
        
        This is the format persisted to the database.
        """
        return {
            # Timing
            "duration_ms_total": self.duration_ms_total,
            "started_at_utc": self.started_at_utc,
            "stage_timings": self.stage_timings,
            
            # RAG
            "rag_search_count": self.rag_search_count,
            "rag_search_ms_total": round(self.rag_search_ms_total, 2),
            "rag_hits_total": self.rag_hits_total,
            "rag_manifest_hash": self.rag_manifest_hash,
            
            # Agents
            "agents_total_calls": self.agents_total_calls,
            "tool_calls_total": self.tool_calls_total,
            
            # Tokens
            "tokens_in_est_total": self.tokens_in_est_total,
            "tokens_out_est_total": self.tokens_out_est_total,
            
            # Quality
            "avg_invest": round(self.avg_invest, 3) if self.avg_invest is not None else None,
            "avg_iso": round(self.avg_iso, 3) if self.avg_iso is not None else None,
            "coverage_score": round(self.coverage_score, 3) if self.coverage_score is not None else None,
            "story_count": self.story_count,
            
            # Storage
            "artifact_count": self.artifact_count,
            "storage_errors": self.storage_errors,
            
            # Status
            "status": self.status,
            "error_message": self.error_message,
        }


# Thread-local storage for current run stats
import threading
_run_stats_storage = threading.local()


def get_current_run_stats() -> Optional[RunStats]:
    """Get the current run stats (if tracking is active)."""
    return getattr(_run_stats_storage, "current", None)


def set_current_run_stats(stats: Optional[RunStats]) -> None:
    """Set the current run stats (or clear with None)."""
    _run_stats_storage.current = stats


def create_run_stats(run_id: str, session_id: str) -> RunStats:
    """Create and set a new RunStats for tracking."""
    stats = RunStats(run_id=run_id, session_id=session_id)
    set_current_run_stats(stats)
    return stats


def finalize_run_stats(
    status: str = "completed",
    error_message: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Finalize current run stats and return as dict.
    
    Clears the current stats after finalization.
    """
    stats = get_current_run_stats()
    if not stats:
        return None
    
    stats.finalize(status=status, error_message=error_message)
    result = stats.to_stats_json()
    set_current_run_stats(None)
    return result
