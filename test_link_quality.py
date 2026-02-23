#!/usr/bin/env python3
"""
Link Quality Test Script for Kimi API Server
Tests latency, throughput, and reliability of the API connection.
"""

import asyncio
import json
import statistics
import sys
import time
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import urljoin

import httpx


@dataclass
class TestResult:
    """Results from a single test."""
    name: str
    endpoint: str
    success: bool
    latency_ms: float
    error: Optional[str] = None
    details: dict = field(default_factory=dict)


@dataclass
class LinkQualityReport:
    """Complete link quality report."""
    target_url: str
    timestamp: float
    total_tests: int = 0
    passed_tests: int = 0
    failed_tests: int = 0
    results: list = field(default_factory=list)
    
    # Latency stats
    latencies: list = field(default_factory=list)
    min_latency: float = 0.0
    max_latency: float = 0.0
    avg_latency: float = 0.0
    median_latency: float = 0.0
    p95_latency: float = 0.0
    p99_latency: float = 0.0
    
    # Throughput stats
    throughput_kbps: float = 0.0
    
    # Reliability
    error_rate: float = 0.0
    packet_loss: float = 0.0
    
    # Grade
    grade: str = "F"
    score: int = 0


class LinkQualityTester:
    """Tests the quality of connection to the Kimi API server."""
    
    def __init__(self, base_url: str, token: Optional[str] = None):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.headers = {}
        if token:
            self.headers["Authorization"] = f"Bearer {token}"
        
        self.results: list[TestResult] = []
        
    def _url(self, path: str) -> str:
        """Build full URL."""
        return urljoin(self.base_url + "/", path.lstrip("/"))
    
    async def _make_request(
        self, 
        client: httpx.AsyncClient,
        method: str,
        path: str,
        json_data: Optional[dict] = None,
        timeout: float = 30.0
    ) -> tuple[bool, float, Optional[str], dict]:
        """Make a request and return (success, latency_ms, error, response_data)."""
        url = self._url(path)
        start_time = time.perf_counter()
        
        try:
            if method == "GET":
                response = await client.get(url, headers=self.headers, timeout=timeout)
            else:
                response = await client.post(
                    url, 
                    headers={**self.headers, "Content-Type": "application/json"},
                    json=json_data,
                    timeout=timeout
                )
            
            latency_ms = (time.perf_counter() - start_time) * 1000
            
            if response.status_code == 200:
                return True, latency_ms, None, response.json()
            elif response.status_code == 401:
                return False, latency_ms, "Unauthorized (401) - Check your API token", {}
            elif response.status_code == 403:
                return False, latency_ms, "Forbidden (403)", {}
            else:
                return False, latency_ms, f"HTTP {response.status_code}", {}
                
        except httpx.TimeoutException:
            latency_ms = (time.perf_counter() - start_time) * 1000
            return False, latency_ms, "Timeout", {}
        except httpx.ConnectError:
            latency_ms = (time.perf_counter() - start_time) * 1000
            return False, latency_ms, "Connection error", {}
        except Exception as e:
            latency_ms = (time.perf_counter() - start_time) * 1000
            return False, latency_ms, str(e), {}
    
    async def test_health_endpoint(self, client: httpx.AsyncClient) -> TestResult:
        """Test basic health endpoint (no auth required)."""
        success, latency, error, data = await self._make_request(client, "GET", "/health")
        
        return TestResult(
            name="Health Check",
            endpoint="/health",
            success=success,
            latency_ms=latency,
            error=error,
            details={"response": data} if data else {}
        )
    
    async def test_diagnostics_endpoint(self, client: httpx.AsyncClient) -> TestResult:
        """Test diagnostics endpoint (no auth required)."""
        success, latency, error, data = await self._make_request(client, "GET", "/diagnostics")
        
        return TestResult(
            name="Diagnostics",
            endpoint="/diagnostics",
            success=success,
            latency_ms=latency,
            error=error,
            details={"response": data} if data else {}
        )
    
    async def test_models_endpoint(self, client: httpx.AsyncClient) -> TestResult:
        """Test OpenAI-compatible models endpoint."""
        success, latency, error, data = await self._make_request(client, "GET", "/v1/models")
        
        model_count = len(data.get("data", [])) if data else 0
        
        return TestResult(
            name="List Models",
            endpoint="/v1/models",
            success=success,
            latency_ms=latency,
            error=error,
            details={"model_count": model_count}
        )
    
    async def test_chat_endpoint(self, client: httpx.AsyncClient) -> TestResult:
        """Test native chat endpoint."""
        payload = {
            "prompt": "Say 'test' and nothing else.",
            "model": "kimi-for-coding"
        }
        
        success, latency, error, data = await self._make_request(
            client, "POST", "/api/chat", payload, timeout=60.0
        )
        
        return TestResult(
            name="Native Chat API",
            endpoint="/api/chat",
            success=success,
            latency_ms=latency,
            error=error,
            details={"has_response": "response" in data if data else False}
        )
    
    async def test_openai_chat_endpoint(self, client: httpx.AsyncClient) -> TestResult:
        """Test OpenAI-compatible chat endpoint."""
        payload = {
            "model": "gpt-4o",
            "messages": [{"role": "user", "content": "Say 'test' and nothing else."}]
        }
        
        success, latency, error, data = await self._make_request(
            client, "POST", "/v1/chat/completions", payload, timeout=60.0
        )
        
        has_choices = "choices" in data and len(data.get("choices", [])) > 0 if data else False
        
        return TestResult(
            name="OpenAI Chat API",
            endpoint="/v1/chat/completions",
            success=success,
            latency_ms=latency,
            error=error,
            details={"has_choices": has_choices}
        )
    
    async def test_latency_baseline(self, client: httpx.AsyncClient, iterations: int = 10) -> list[TestResult]:
        """Run multiple health checks to measure baseline latency."""
        results = []
        for i in range(iterations):
            result = await self.test_health_endpoint(client)
            result.name = f"Latency Test #{i+1}"
            results.append(result)
            await asyncio.sleep(0.1)  # Small delay between requests
        return results
    
    async def test_throughput(self, client: httpx.AsyncClient) -> TestResult:
        """Test throughput by measuring time to fetch a larger response."""
        # Use diagnostics endpoint which typically has more data
        start_time = time.perf_counter()
        success, latency, error, data = await self._make_request(
            client, "GET", "/diagnostics"
        )
        total_time = (time.perf_counter() - start_time) * 1000
        
        # Estimate response size
        if data:
            response_size_kb = len(json.dumps(data)) / 1024
            throughput_kbps = (response_size_kb / (total_time / 1000)) if total_time > 0 else 0
        else:
            response_size_kb = 0
            throughput_kbps = 0
        
        return TestResult(
            name="Throughput Test",
            endpoint="/diagnostics",
            success=success,
            latency_ms=total_time,
            error=error,
            details={
                "response_size_kb": round(response_size_kb, 2),
                "throughput_kbps": round(throughput_kbps, 2)
            }
        )
    
    async def run_all_tests(self) -> LinkQualityReport:
        """Run complete link quality test suite."""
        print(f"\n{'='*60}")
        print(f"Link Quality Test: {self.base_url}")
        print(f"{'='*60}\n")
        
        limits = httpx.Limits(max_keepalive_connections=10, max_connections=20)
        async with httpx.AsyncClient(limits=limits, http2=False) as client:
            # Run tests
            print("Running tests...")
            
            # 1. Basic connectivity
            print("  - Testing basic connectivity (health endpoint)...")
            self.results.append(await self.test_health_endpoint(client))
            
            # 2. Diagnostics
            print("  - Testing diagnostics endpoint...")
            self.results.append(await self.test_diagnostics_endpoint(client))
            
            # 3. Models endpoint (requires auth)
            print("  - Testing models endpoint...")
            self.results.append(await self.test_models_endpoint(client))
            
            # 4. Native chat (requires auth, tests AI response time)
            print("  - Testing native chat API (this may take a few seconds)...")
            self.results.append(await self.test_chat_endpoint(client))
            
            # 5. OpenAI-compatible chat (requires auth)
            print("  - Testing OpenAI-compatible chat API...")
            self.results.append(await self.test_openai_chat_endpoint(client))
            
            # 6. Latency baseline (10 iterations)
            print("  - Running latency baseline (10 iterations)...")
            self.results.extend(await self.test_latency_baseline(client, iterations=10))
            
            # 7. Throughput test
            print("  - Testing throughput...")
            self.results.append(await self.test_throughput(client))
        
        # Generate report
        return self._generate_report()
    
    def _generate_report(self) -> LinkQualityReport:
        """Generate comprehensive report from test results."""
        report = LinkQualityReport(
            target_url=self.base_url,
            timestamp=time.time()
        )
        
        report.results = self.results
        report.total_tests = len(self.results)
        report.passed_tests = sum(1 for r in self.results if r.success)
        report.failed_tests = sum(1 for r in self.results if not r.success)
        
        # Collect latencies from successful tests
        report.latencies = [r.latency_ms for r in self.results if r.success]
        
        if report.latencies:
            report.min_latency = min(report.latencies)
            report.max_latency = max(report.latencies)
            report.avg_latency = statistics.mean(report.latencies)
            report.median_latency = statistics.median(report.latencies)
            
            # Calculate percentiles
            sorted_latencies = sorted(report.latencies)
            p95_idx = int(len(sorted_latencies) * 0.95)
            p99_idx = int(len(sorted_latencies) * 0.99)
            report.p95_latency = sorted_latencies[min(p95_idx, len(sorted_latencies)-1)]
            report.p99_latency = sorted_latencies[min(p99_idx, len(sorted_latencies)-1)]
        
        # Error rate
        report.error_rate = (report.failed_tests / report.total_tests * 100) if report.total_tests > 0 else 0
        
        # Throughput from throughput test
        throughput_test = next((r for r in self.results if r.name == "Throughput Test"), None)
        if throughput_test and throughput_test.success:
            report.throughput_kbps = throughput_test.details.get("throughput_kbps", 0)
        
        # Calculate grade
        report.score = self._calculate_score(report)
        report.grade = self._score_to_grade(report.score)
        
        return report
    
    def _calculate_score(self, report: LinkQualityReport) -> int:
        """Calculate quality score (0-100)."""
        score = 100
        
        # Deduct for errors
        score -= int(report.error_rate * 2)  # -2 points per % error rate
        
        # Deduct for high latency
        if report.avg_latency > 500:
            score -= 20
        elif report.avg_latency > 200:
            score -= 10
        elif report.avg_latency > 100:
            score -= 5
        
        # Deduct for high p95 latency (indicates inconsistency)
        if report.p95_latency > 1000:
            score -= 15
        elif report.p95_latency > 500:
            score -= 10
        elif report.p95_latency > 200:
            score -= 5
        
        # Deduct for high jitter (max - min latency)
        jitter = report.max_latency - report.min_latency
        if jitter > 500:
            score -= 10
        elif jitter > 200:
            score -= 5
        
        return max(0, score)
    
    def _score_to_grade(self, score: int) -> str:
        """Convert score to letter grade."""
        if score >= 95:
            return "A+"
        elif score >= 90:
            return "A"
        elif score >= 85:
            return "A-"
        elif score >= 80:
            return "B+"
        elif score >= 75:
            return "B"
        elif score >= 70:
            return "B-"
        elif score >= 65:
            return "C+"
        elif score >= 60:
            return "C"
        elif score >= 55:
            return "C-"
        elif score >= 50:
            return "D"
        else:
            return "F"
    
    def print_report(self, report: LinkQualityReport):
        """Print formatted report."""
        print(f"\n{'='*60}")
        print(f"LINK QUALITY REPORT")
        print(f"{'='*60}")
        print(f"Target URL: {report.target_url}")
        print(f"Test Time: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(report.timestamp))}")
        print(f"{'='*60}\n")
        
        # Summary
        grade_color = {
            "A+": "\033[92m", "A": "\033[92m", "A-": "\033[92m",
            "B+": "\033[93m", "B": "\033[93m", "B-": "\033[93m",
            "C+": "\033[93m", "C": "\033[93m", "C-": "\033[93m",
            "D": "\033[91m", "F": "\033[91m"
        }.get(report.grade, "\033[0m")
        reset = "\033[0m"
        
        print(f"OVERALL GRADE: {grade_color}{report.grade}{reset} (Score: {report.score}/100)")
        print(f"\nTest Results:")
        print(f"  Total Tests:  {report.total_tests}")
        print(f"  Passed:       {report.passed_tests} ✓")
        print(f"  Failed:       {report.failed_tests} ✗")
        print(f"  Error Rate:   {report.error_rate:.1f}%")
        
        print(f"\nLatency Statistics:")
        if report.latencies:
            print(f"  Min:     {report.min_latency:8.2f} ms")
            print(f"  Max:     {report.max_latency:8.2f} ms")
            print(f"  Avg:     {report.avg_latency:8.2f} ms")
            print(f"  Median:  {report.median_latency:8.2f} ms")
            print(f"  P95:     {report.p95_latency:8.2f} ms")
            print(f"  P99:     {report.p99_latency:8.2f} ms")
            print(f"  Jitter:  {report.max_latency - report.min_latency:8.2f} ms")
        else:
            print("  No successful latency measurements")
        
        print(f"\nThroughput:")
        print(f"  {report.throughput_kbps:.2f} KB/s")
        
        # Detailed results
        print(f"\n{'='*60}")
        print(f"DETAILED RESULTS")
        print(f"{'='*60}")
        
        for result in report.results:
            status = "✓" if result.success else "✗"
            status_color = "\033[92m" if result.success else "\033[91m"
            
            print(f"\n{status_color}{status}{reset} {result.name}")
            print(f"   Endpoint: {result.endpoint}")
            print(f"   Latency:  {result.latency_ms:.2f} ms")
            
            if result.error:
                print(f"   Error:    {result.error}")
            
            if result.details:
                for key, value in result.details.items():
                    if key != "response":
                        print(f"   {key}: {value}")
        
        print(f"\n{'='*60}")
        print(f"END OF REPORT")
        print(f"{'='*60}\n")
        
        # Recommendations
        self._print_recommendations(report)
    
    def _print_recommendations(self, report: LinkQualityReport):
        """Print recommendations based on test results."""
        print("RECOMMENDATIONS:")
        print("-" * 40)
        
        if report.score >= 90:
            print("✓ Excellent connection quality!")
            print("  Your link is suitable for production use.")
        elif report.score >= 75:
            print("~ Good connection quality")
            print("  The link is usable but may have occasional issues.")
        elif report.score >= 60:
            print("! Fair connection quality")
            print("  Consider investigating latency spikes or errors.")
        else:
            print("✗ Poor connection quality")
            print("  The link has significant issues and needs attention.")
        
        # Specific recommendations
        if report.error_rate > 10:
            print("\n  • High error rate detected:")
            print("    - Check API token validity")
            print("    - Verify server is running and accessible")
            print("    - Check network connectivity")
        
        if report.avg_latency > 500:
            print("\n  • High average latency:")
            print("    - Consider using a closer server")
            print("    - Check for network congestion")
            print("    - May impact real-time applications")
        
        jitter = report.max_latency - report.min_latency
        if jitter > 200:
            print("\n  • High jitter (inconsistent latency):")
            print("    - Indicates network instability")
            print("    - May cause timeout issues")
            print("    - Consider implementing retry logic")
        
        if report.p95_latency > 1000:
            print("\n  • High P95 latency:")
            print("    - Some requests experience significant delays")
            print("    - Increase timeout settings in your client")
        
        print()


async def main():
    """Main entry point."""
    import os
    
    # Parse arguments
    target = sys.argv[1] if len(sys.argv) > 1 else None
    
    # Default targets to test
    targets = []
    
    if target:
        targets.append(target)
    else:
        # Test both local and public endpoints if available
        targets.append("http://localhost:8000")
        
        # Check if cloudflare tunnel is configured
        if os.path.exists("/home/gslee/.cloudflared"):
            targets.append("https://kimi.oj.ax")
    
    # Get API token from environment or .env file
    token = os.environ.get("API_SECRET_TOKEN")
    if not token and os.path.exists(".env"):
        with open(".env") as f:
            for line in f:
                if line.startswith("API_SECRET_TOKEN="):
                    token = line.strip().split("=", 1)[1].strip('"\'')
                    break
    
    # Run tests for each target
    for url in targets:
        tester = LinkQualityTester(url, token)
        try:
            report = await tester.run_all_tests()
            tester.print_report(report)
        except Exception as e:
            print(f"\nError testing {url}: {e}")
            print("Make sure the server is running and accessible.\n")


if __name__ == "__main__":
    asyncio.run(main())
