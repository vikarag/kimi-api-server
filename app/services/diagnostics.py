import asyncio
import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class Diagnostics:
    """Simple diagnostics collector for API requests."""
    
    active_requests: int = 0
    total_requests: int = 0
    error_count: int = 0
    latencies: list = field(default_factory=list)
    path_counts: dict = field(default_factory=lambda: defaultdict(int))
    status_counts: dict = field(default_factory=lambda: defaultdict(int))
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    _max_latencies: int = 1000
    
    def start(self):
        """Start background tasks if needed."""
        logger.info("Diagnostics started")
    
    def inc_active(self):
        self.active_requests += 1
        self.total_requests += 1
    
    def dec_active(self):
        self.active_requests = max(0, self.active_requests - 1)
    
    def record(self, method: str, path: str, status_code: int, duration_ms: int):
        """Record a request."""
        self.latencies.append(duration_ms)
        if len(self.latencies) > self._max_latencies:
            self.latencies = self.latencies[-self._max_latencies:]
        
        self.path_counts[path] += 1
        self.status_counts[status_code] += 1
        
        if status_code >= 400:
            self.error_count += 1
    
    def analyze(self) -> dict:
        """Return diagnostic analysis."""
        if not self.latencies:
            avg_latency = 0
            p99_latency = 0
        else:
            sorted_lat = sorted(self.latencies)
            avg_latency = sum(sorted_lat) / len(sorted_lat)
            p99_index = int(len(sorted_lat) * 0.99)
            p99_latency = sorted_lat[p99_index] if p99_index < len(sorted_lat) else sorted_lat[-1]
        
        return {
            "active_requests": self.active_requests,
            "total_requests": self.total_requests,
            "error_count": self.error_count,
            "avg_latency_ms": round(avg_latency, 2),
            "p99_latency_ms": round(p99_latency, 2),
            "top_paths": dict(sorted(self.path_counts.items(), key=lambda x: -x[1])[:10]),
            "status_codes": dict(self.status_counts),
        }


# Singleton
diagnostics = Diagnostics()
