"""
In-Memory Metrics Collector for AIMARES API

Provides Prometheus-style metrics with:
- Counters (monotonic, only increase)
- Gauges (can go up or down)
- Histograms (distribution of values with buckets)

Thread-safe using locks. Designed for single-process deployment.
For multi-process, use Redis-backed metrics or real Prometheus.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple


# Default histogram buckets for latency (ms)
DEFAULT_LATENCY_BUCKETS = [5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000]


@dataclass
class Counter:
    """Monotonically increasing counter."""
    value: float = 0.0
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    
    def inc(self, amount: float = 1.0) -> None:
        with self.lock:
            self.value += amount
    
    def get(self) -> float:
        with self.lock:
            return self.value


@dataclass
class Gauge:
    """Value that can go up or down."""
    value: float = 0.0
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    
    def set(self, value: float) -> None:
        with self.lock:
            self.value = value
    
    def inc(self, amount: float = 1.0) -> None:
        with self.lock:
            self.value += amount
    
    def dec(self, amount: float = 1.0) -> None:
        with self.lock:
            self.value -= amount
    
    def get(self) -> float:
        with self.lock:
            return self.value


@dataclass
class Histogram:
    """
    Distribution of values across buckets.
    
    Buckets are cumulative (each bucket includes values <= threshold).
    Also tracks sum and count for computing mean.
    """
    buckets: List[float] = field(default_factory=lambda: DEFAULT_LATENCY_BUCKETS.copy())
    bucket_counts: Dict[float, int] = field(default_factory=dict)
    sum_value: float = 0.0
    count: int = 0
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    
    def __post_init__(self):
        # Initialize bucket counts
        for b in self.buckets:
            self.bucket_counts[b] = 0
        # +Inf bucket
        self.bucket_counts[float("inf")] = 0
    
    def observe(self, value: float) -> None:
        with self.lock:
            self.sum_value += value
            self.count += 1
            # Update buckets (cumulative)
            for bucket in self.buckets:
                if value <= bucket:
                    self.bucket_counts[bucket] += 1
            # Always increment +Inf
            self.bucket_counts[float("inf")] += 1
    
    def get_buckets(self) -> Dict[float, int]:
        with self.lock:
            return self.bucket_counts.copy()
    
    def get_count(self) -> int:
        with self.lock:
            return self.count
    
    def get_sum(self) -> float:
        with self.lock:
            return self.sum_value


class MetricsCollector:
    """
    Central metrics collector with labeled metrics support.
    
    Labels are encoded as tuple of (key, value) pairs for hashability.
    """
    
    def __init__(self):
        self._lock = threading.Lock()
        self._counters: Dict[str, Dict[Tuple[Tuple[str, str], ...], Counter]] = defaultdict(dict)
        self._gauges: Dict[str, Dict[Tuple[Tuple[str, str], ...], Gauge]] = defaultdict(dict)
        self._histograms: Dict[str, Dict[Tuple[Tuple[str, str], ...], Histogram]] = defaultdict(dict)
        self._start_time = time.time()
    
    def _labels_to_key(self, labels: Optional[Dict[str, str]]) -> Tuple[Tuple[str, str], ...]:
        """Convert labels dict to hashable tuple."""
        if not labels:
            return ()
        return tuple(sorted(labels.items()))
    
    # Counter methods
    def counter_inc(self, name: str, amount: float = 1.0, labels: Optional[Dict[str, str]] = None) -> None:
        """Increment a counter."""
        key = self._labels_to_key(labels)
        with self._lock:
            if key not in self._counters[name]:
                self._counters[name][key] = Counter()
        self._counters[name][key].inc(amount)
    
    def counter_get(self, name: str, labels: Optional[Dict[str, str]] = None) -> float:
        """Get counter value."""
        key = self._labels_to_key(labels)
        with self._lock:
            if key not in self._counters[name]:
                return 0.0
        return self._counters[name][key].get()
    
    # Gauge methods
    def gauge_set(self, name: str, value: float, labels: Optional[Dict[str, str]] = None) -> None:
        """Set a gauge value."""
        key = self._labels_to_key(labels)
        with self._lock:
            if key not in self._gauges[name]:
                self._gauges[name][key] = Gauge()
        self._gauges[name][key].set(value)
    
    def gauge_inc(self, name: str, amount: float = 1.0, labels: Optional[Dict[str, str]] = None) -> None:
        """Increment a gauge."""
        key = self._labels_to_key(labels)
        with self._lock:
            if key not in self._gauges[name]:
                self._gauges[name][key] = Gauge()
        self._gauges[name][key].inc(amount)
    
    def gauge_dec(self, name: str, amount: float = 1.0, labels: Optional[Dict[str, str]] = None) -> None:
        """Decrement a gauge."""
        key = self._labels_to_key(labels)
        with self._lock:
            if key not in self._gauges[name]:
                self._gauges[name][key] = Gauge()
        self._gauges[name][key].dec(amount)
    
    def gauge_get(self, name: str, labels: Optional[Dict[str, str]] = None) -> float:
        """Get gauge value."""
        key = self._labels_to_key(labels)
        with self._lock:
            if key not in self._gauges[name]:
                return 0.0
        return self._gauges[name][key].get()
    
    # Histogram methods
    def histogram_observe(
        self,
        name: str,
        value: float,
        labels: Optional[Dict[str, str]] = None,
        buckets: Optional[List[float]] = None,
    ) -> None:
        """Record a value in a histogram."""
        key = self._labels_to_key(labels)
        with self._lock:
            if key not in self._histograms[name]:
                self._histograms[name][key] = Histogram(buckets=buckets or DEFAULT_LATENCY_BUCKETS.copy())
        self._histograms[name][key].observe(value)
    
    def histogram_get(self, name: str, labels: Optional[Dict[str, str]] = None) -> Optional[Histogram]:
        """Get histogram object."""
        key = self._labels_to_key(labels)
        with self._lock:
            return self._histograms[name].get(key)
    
    # Export methods
    def export_prometheus(self) -> str:
        """Export all metrics in Prometheus text format."""
        lines: List[str] = []
        
        # Process time
        uptime = time.time() - self._start_time
        lines.append(f"# HELP process_uptime_seconds Time since process start")
        lines.append(f"# TYPE process_uptime_seconds gauge")
        lines.append(f"process_uptime_seconds {uptime:.2f}")
        lines.append("")
        
        # Counters
        with self._lock:
            for name, labeled_counters in self._counters.items():
                lines.append(f"# TYPE {name} counter")
                for labels_key, counter in labeled_counters.items():
                    labels_str = self._format_labels(labels_key)
                    lines.append(f"{name}{labels_str} {counter.get()}")
                lines.append("")
        
        # Gauges
        with self._lock:
            for name, labeled_gauges in self._gauges.items():
                lines.append(f"# TYPE {name} gauge")
                for labels_key, gauge in labeled_gauges.items():
                    labels_str = self._format_labels(labels_key)
                    lines.append(f"{name}{labels_str} {gauge.get()}")
                lines.append("")
        
        # Histograms
        with self._lock:
            for name, labeled_histograms in self._histograms.items():
                lines.append(f"# TYPE {name} histogram")
                for labels_key, hist in labeled_histograms.items():
                    base_labels = self._format_labels(labels_key, include_braces=False)
                    buckets = hist.get_buckets()
                    
                    # Bucket lines
                    for bucket_le, count in sorted(buckets.items()):
                        le_str = "+Inf" if bucket_le == float("inf") else str(bucket_le)
                        if base_labels:
                            lines.append(f'{name}_bucket{{{base_labels},le="{le_str}"}} {count}')
                        else:
                            lines.append(f'{name}_bucket{{le="{le_str}"}} {count}')
                    
                    # Sum and count
                    labels_str = self._format_labels(labels_key)
                    lines.append(f"{name}_sum{labels_str} {hist.get_sum():.2f}")
                    lines.append(f"{name}_count{labels_str} {hist.get_count()}")
                lines.append("")
        
        return "\n".join(lines)
    
    def export_json(self) -> Dict[str, Any]:
        """Export all metrics as JSON for /metrics endpoint."""
        result: Dict[str, Any] = {
            "collected_at": datetime.now(timezone.utc).isoformat(),
            "uptime_seconds": round(time.time() - self._start_time, 2),
            "counters": {},
            "gauges": {},
            "histograms": {},
        }
        
        with self._lock:
            # Counters
            for name, labeled_counters in self._counters.items():
                result["counters"][name] = {}
                for labels_key, counter in labeled_counters.items():
                    labels_str = self._labels_key_to_str(labels_key)
                    result["counters"][name][labels_str or "_total"] = counter.get()
            
            # Gauges
            for name, labeled_gauges in self._gauges.items():
                result["gauges"][name] = {}
                for labels_key, gauge in labeled_gauges.items():
                    labels_str = self._labels_key_to_str(labels_key)
                    result["gauges"][name][labels_str or "_value"] = gauge.get()
            
            # Histograms (simplified)
            for name, labeled_histograms in self._histograms.items():
                result["histograms"][name] = {}
                for labels_key, hist in labeled_histograms.items():
                    labels_str = self._labels_key_to_str(labels_key)
                    result["histograms"][name][labels_str or "_dist"] = {
                        "count": hist.get_count(),
                        "sum": round(hist.get_sum(), 2),
                        "mean": round(hist.get_sum() / hist.get_count(), 2) if hist.get_count() > 0 else 0,
                    }
        
        return result
    
    def _format_labels(self, labels_key: Tuple[Tuple[str, str], ...], include_braces: bool = True) -> str:
        """Format labels for Prometheus output."""
        if not labels_key:
            return "" if not include_braces else ""
        parts = [f'{k}="{v}"' for k, v in labels_key]
        inner = ",".join(parts)
        return f"{{{inner}}}" if include_braces else inner
    
    def _labels_key_to_str(self, labels_key: Tuple[Tuple[str, str], ...]) -> str:
        """Convert labels key to readable string for JSON."""
        if not labels_key:
            return ""
        return ",".join(f"{k}={v}" for k, v in labels_key)


# Global metrics instance
metrics = MetricsCollector()


# Convenience functions
def increment_counter(name: str, amount: float = 1.0, labels: Optional[Dict[str, str]] = None) -> None:
    """Increment a counter."""
    metrics.counter_inc(name, amount, labels)


def observe_histogram(name: str, value: float, labels: Optional[Dict[str, str]] = None) -> None:
    """Record a value in a histogram."""
    metrics.histogram_observe(name, value, labels)


def set_gauge(name: str, value: float, labels: Optional[Dict[str, str]] = None) -> None:
    """Set a gauge value."""
    metrics.gauge_set(name, value, labels)


# Pre-defined metric names for consistency
class MetricNames:
    """Standard metric names used across the application."""
    
    # HTTP
    HTTP_REQUESTS_TOTAL = "http_requests_total"
    HTTP_REQUEST_DURATION_MS = "http_request_duration_ms"
    
    # Pipeline/Runs
    RUNS_STARTED_TOTAL = "runs_started_total"
    RUNS_COMPLETED_TOTAL = "runs_completed_total"
    RUNS_FAILED_TOTAL = "runs_failed_total"
    RUNS_STORAGE_ERROR_TOTAL = "runs_storage_error_total"
    RUNS_IN_PROGRESS = "runs_in_progress"
    
    # RAG
    RAG_SEARCH_TOTAL = "rag_search_total"
    RAG_SEARCH_DURATION_MS = "rag_search_duration_ms"
    RAG_INDEX_LOADED = "rag_index_loaded"
    
    # Quality
    QUALITY_AVG_INVEST = "quality_avg_invest"
    QUALITY_AVG_ISO = "quality_avg_iso"
    
    # Tokens
    TOKENS_IN_TOTAL = "tokens_in_total"
    TOKENS_OUT_TOTAL = "tokens_out_total"

    # Jira integration
    JIRA_PULL_EVENTS_TOTAL = "jira_pull_events_total"
    JIRA_PULL_DURATION_MS = "jira_pull_duration_ms"
    JIRA_EPICS_CREATED_TOTAL = "jira_epics_created_total"
    JIRA_SPRINTS_CREATED_TOTAL = "jira_sprints_created_total"
    JIRA_STORY_EPIC_ASSIGN_FAILED_TOTAL = "jira_story_epic_assign_failed_total"
    JIRA_STORY_SPRINT_ASSIGN_FAILED_TOTAL = "jira_story_sprint_assign_failed_total"
    JIRA_PLANNING_DURATION_MS = "jira_planning_duration_ms"
