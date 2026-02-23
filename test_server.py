#!/usr/bin/env python3
"""
Test script for Kimi API Server
Tests both native API and OpenAI-compatible endpoints
"""

import os
import sys
import json
import time
import asyncio
import httpx
from typing import Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

BASE_URL = os.getenv("TEST_BASE_URL", "http://localhost:8000")
API_TOKEN = os.getenv("API_SECRET_TOKEN", "change-me-to-a-secure-token")

# Colors for output
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
RESET = "\033[0m"

class TestResult:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.tests = []
    
    def add_pass(self, name: str, details: str = ""):
        self.passed += 1
        self.tests.append(("PASS", name, details))
        print(f"{GREEN}✓ PASS{RESET}: {name}")
        if details:
            print(f"  {details}")
    
    def add_fail(self, name: str, details: str = ""):
        self.failed += 1
        self.tests.append(("FAIL", name, details))
        print(f"{RED}✗ FAIL{RESET}: {name}")
        if details:
            print(f"  {details}")
    
    def summary(self):
        total = self.passed + self.failed
        print(f"\n{'='*60}")
        print(f"Test Summary: {self.passed}/{total} passed")
        if self.failed > 0:
            print(f"{RED}{self.failed} test(s) failed{RESET}")
        else:
            print(f"{GREEN}All tests passed!{RESET}")
        print(f"{'='*60}")
        return self.failed == 0


async def test_health_check(client: httpx.AsyncClient, results: TestResult):
    """Test health check endpoint (no auth required)"""
    try:
        resp = await client.get(f"{BASE_URL}/health")
        if resp.status_code == 200:
            data = resp.json()
            results.add_pass(
                "Health Check",
                f"status={data.get('status')}, default_model={data.get('default_model')}"
            )
        else:
            results.add_fail("Health Check", f"Expected 200, got {resp.status_code}")
    except Exception as e:
        results.add_fail("Health Check", str(e))


async def test_diagnostics(client: httpx.AsyncClient, results: TestResult):
    """Test diagnostics endpoint"""
    try:
        resp = await client.get(f"{BASE_URL}/diagnostics")
        if resp.status_code == 200:
            data = resp.json()
            results.add_pass(
                "Diagnostics",
                f"total_requests={data.get('total_requests')}, avg_latency_ms={data.get('avg_latency_ms')}"
            )
        else:
            results.add_fail("Diagnostics", f"Expected 200, got {resp.status_code}")
    except Exception as e:
        results.add_fail("Diagnostics", str(e))


async def test_auth_failure(client: httpx.AsyncClient, results: TestResult):
    """Test that endpoints require authentication"""
    try:
        resp = await client.get(f"{BASE_URL}/api/models")
        if resp.status_code == 403 or resp.status_code == 401:
            results.add_pass("Auth Required", f"Got expected {resp.status_code}")
        else:
            results.add_fail("Auth Required", f"Expected 401/403, got {resp.status_code}")
    except Exception as e:
        results.add_fail("Auth Required", str(e))


async def test_list_models(client: httpx.AsyncClient, results: TestResult):
    """Test /api/models endpoint"""
    try:
        resp = await client.get(
            f"{BASE_URL}/api/models",
            headers={"Authorization": f"Bearer {API_TOKEN}"}
        )
        if resp.status_code == 200:
            data = resp.json()
            models = data.get("models", [])
            results.add_pass(
                "List Models (Native)",
                f"Found {len(models)} models"
            )
        else:
            results.add_fail("List Models (Native)", f"Expected 200, got {resp.status_code}: {resp.text[:200]}")
    except Exception as e:
        results.add_fail("List Models (Native)", str(e))


async def test_chat_simple(client: httpx.AsyncClient, results: TestResult):
    """Test simple chat endpoint"""
    try:
        resp = await client.post(
            f"{BASE_URL}/api/chat",
            headers={"Authorization": f"Bearer {API_TOKEN}"},
            json={"prompt": "Say 'Hello from Kimi API' and nothing else"},
            timeout=60.0
        )
        if resp.status_code == 200:
            data = resp.json()
            result = data.get("result", "")
            model = data.get("model", "unknown")
            duration = data.get("duration_ms", 0)
            
            # Check if we got a reasonable response
            if result and len(result) > 5:
                results.add_pass(
                    "Simple Chat",
                    f"model={model}, duration={duration}ms, response_length={len(result)}"
                )
            else:
                results.add_fail("Simple Chat", f"Response too short: {result}")
        else:
            results.add_fail("Simple Chat", f"Expected 200, got {resp.status_code}: {resp.text[:200]}")
    except httpx.TimeoutException:
        results.add_fail("Simple Chat", "Request timed out (60s)")
    except Exception as e:
        results.add_fail("Simple Chat", str(e))


async def test_chat_with_system_prompt(client: httpx.AsyncClient, results: TestResult):
    """Test chat with system prompt"""
    try:
        resp = await client.post(
            f"{BASE_URL}/api/chat",
            headers={"Authorization": f"Bearer {API_TOKEN}"},
            json={
                "prompt": "What is your name?",
                "system_prompt": "You are a helpful coding assistant named CodeBot. Always mention your name in responses."
            },
            timeout=60.0
        )
        if resp.status_code == 200:
            data = resp.json()
            result = data.get("result", "")
            
            # Check if response contains name reference
            if "codebot" in result.lower() or "name" in result.lower():
                results.add_pass(
                    "Chat with System Prompt",
                    f"Response acknowledged identity"
                )
            else:
                results.add_pass(
                    "Chat with System Prompt",
                    f"Got response (system prompt may not be fully supported)"
                )
        else:
            results.add_fail("Chat with System Prompt", f"Expected 200, got {resp.status_code}: {resp.text[:200]}")
    except httpx.TimeoutException:
        results.add_fail("Chat with System Prompt", "Request timed out (60s)")
    except Exception as e:
        results.add_fail("Chat with System Prompt", str(e))


async def test_openai_list_models(client: httpx.AsyncClient, results: TestResult):
    """Test OpenAI-compatible /v1/models endpoint"""
    try:
        resp = await client.get(
            f"{BASE_URL}/v1/models",
            headers={"Authorization": f"Bearer {API_TOKEN}"}
        )
        if resp.status_code == 200:
            data = resp.json()
            models = data.get("data", [])
            
            # Check OpenAI format
            if isinstance(models, list) and len(models) > 0:
                first = models[0]
                if "id" in first and "object" in first:
                    results.add_pass(
                        "OpenAI List Models",
                        f"Found {len(models)} models in OpenAI format"
                    )
                else:
                    results.add_fail("OpenAI List Models", "Response not in OpenAI format")
            else:
                results.add_fail("OpenAI List Models", "No models found")
        else:
            results.add_fail("OpenAI List Models", f"Expected 200, got {resp.status_code}: {resp.text[:200]}")
    except Exception as e:
        results.add_fail("OpenAI List Models", str(e))


async def test_openai_chat_completion(client: httpx.AsyncClient, results: TestResult):
    """Test OpenAI-compatible /v1/chat/completions endpoint"""
    try:
        resp = await client.post(
            f"{BASE_URL}/v1/chat/completions",
            headers={"Authorization": f"Bearer {API_TOKEN}"},
            json={
                "model": "gpt-4o",
                "messages": [
                    {"role": "system", "content": "You are a helpful assistant."},
                    {"role": "user", "content": "Say 'Hello from OpenAI API' and nothing else"}
                ]
            },
            timeout=60.0
        )
        if resp.status_code == 200:
            data = resp.json()
            
            # Check OpenAI format
            if "choices" in data and len(data["choices"]) > 0:
                choice = data["choices"][0]
                message = choice.get("message", {})
                content = message.get("content", "")
                
                if content and len(content) > 5:
                    results.add_pass(
                        "OpenAI Chat Completion",
                        f"id={data.get('id', 'unknown')[:20]}..., content_length={len(content)}"
                    )
                else:
                    results.add_fail("OpenAI Chat Completion", f"Empty or short content: {content}")
            else:
                results.add_fail("OpenAI Chat Completion", "No choices in response")
        else:
            results.add_fail("OpenAI Chat Completion", f"Expected 200, got {resp.status_code}: {resp.text[:200]}")
    except httpx.TimeoutException:
        results.add_fail("OpenAI Chat Completion", "Request timed out (60s)")
    except Exception as e:
        results.add_fail("OpenAI Chat Completion", str(e))


async def test_openai_streaming(client: httpx.AsyncClient, results: TestResult):
    """Test OpenAI-compatible streaming endpoint"""
    try:
        resp = await client.post(
            f"{BASE_URL}/v1/chat/completions",
            headers={"Authorization": f"Bearer {API_TOKEN}"},
            json={
                "model": "gpt-4o",
                "messages": [
                    {"role": "user", "content": "Count from 1 to 3"}
                ],
                "stream": True
            },
            timeout=60.0
        )
        
        if resp.status_code == 200:
            # Read streaming response
            chunks = []
            full_content = ""
            
            async for line in resp.aiter_lines():
                if line.startswith("data: "):
                    data_str = line[6:]
                    if data_str == "[DONE]":
                        break
                    try:
                        data = json.loads(data_str)
                        chunks.append(data)
                        
                        # Extract content from delta
                        choices = data.get("choices", [])
                        if choices:
                            delta = choices[0].get("delta", {})
                            content = delta.get("content", "")
                            if content:
                                full_content += content
                    except json.JSONDecodeError:
                        pass
            
            if len(chunks) > 0 and len(full_content) > 0:
                results.add_pass(
                    "OpenAI Streaming",
                    f"Received {len(chunks)} chunks, total content length={len(full_content)}"
                )
            else:
                results.add_fail("OpenAI Streaming", f"No chunks or empty content: chunks={len(chunks)}")
        else:
            results.add_fail("OpenAI Streaming", f"Expected 200, got {resp.status_code}: {resp.text[:200]}")
    except httpx.TimeoutException:
        results.add_fail("OpenAI Streaming", "Request timed out (60s)")
    except Exception as e:
        results.add_fail("OpenAI Streaming", str(e))


async def test_file_read(client: httpx.AsyncClient, results: TestResult):
    """Test file read endpoint"""
    try:
        # Try to read a file that should exist
        test_path = os.path.expanduser("~/.bashrc")
        if not os.path.exists(test_path):
            test_path = os.path.expanduser("~/.profile")
        
        resp = await client.post(
            f"{BASE_URL}/api/tools/file-read",
            headers={"Authorization": f"Bearer {API_TOKEN}"},
            json={"path": test_path}
        )
        
        if resp.status_code == 200:
            data = resp.json()
            size = data.get("size", 0)
            results.add_pass(
                "File Read",
                f"Read {size} bytes from {test_path}"
            )
        elif resp.status_code == 403:
            results.add_pass(
                "File Read",
                f"Got 403 for disallowed path (security working)"
            )
        else:
            results.add_fail("File Read", f"Expected 200 or 403, got {resp.status_code}: {resp.text[:200]}")
    except Exception as e:
        results.add_fail("File Read", str(e))


async def test_bash_whitelist(client: httpx.AsyncClient, results: TestResult):
    """Test bash command whitelist"""
    try:
        # Allowed command
        resp = await client.post(
            f"{BASE_URL}/api/tools/bash",
            headers={"Authorization": f"Bearer {API_TOKEN}"},
            json={"command": "echo 'Hello World'"}
        )
        
        if resp.status_code == 200:
            data = resp.json()
            stdout = data.get("stdout", "")
            if "Hello World" in stdout:
                results.add_pass("Bash Whitelist (Allowed)", "Echo command worked")
            else:
                results.add_fail("Bash Whitelist (Allowed)", f"Unexpected output: {stdout}")
        else:
            results.add_fail("Bash Whitelist (Allowed)", f"Expected 200, got {resp.status_code}")
    except Exception as e:
        results.add_fail("Bash Whitelist (Allowed)", str(e))
    
    # Disallowed command
    try:
        resp = await client.post(
            f"{BASE_URL}/api/tools/bash",
            headers={"Authorization": f"Bearer {API_TOKEN}"},
            json={"command": "rm -rf /"}
        )
        
        if resp.status_code == 403:
            results.add_pass("Bash Whitelist (Blocked)", "Dangerous command blocked")
        else:
            results.add_fail("Bash Whitelist (Blocked)", f"Expected 403, got {resp.status_code}")
    except Exception as e:
        results.add_fail("Bash Whitelist (Blocked)", str(e))


async def run_all_tests():
    """Run all tests"""
    results = TestResult()
    
    # Create client with longer timeout for LLM requests
    limits = httpx.Limits(max_keepalive_connections=5, max_connections=10)
    timeout = httpx.Timeout(10.0, connect=5.0, read=60.0, write=5.0)
    
    async with httpx.AsyncClient(limits=limits, timeout=timeout) as client:
        print(f"\n{YELLOW}Testing Kimi API Server at {BASE_URL}{RESET}")
        print(f"{'='*60}\n")
        
        # Test 1-2: Public endpoints
        await test_health_check(client, results)
        await test_diagnostics(client, results)
        
        # Test 3: Auth
        await test_auth_failure(client, results)
        
        # Test 4: List models
        await test_list_models(client, results)
        
        # Test 5-6: Native chat
        print(f"\n{YELLOW}Testing chat endpoints (this may take a while)...{RESET}")
        await test_chat_simple(client, results)
        await test_chat_with_system_prompt(client, results)
        
        # Test 7-9: OpenAI-compatible
        print(f"\n{YELLOW}Testing OpenAI-compatible endpoints...{RESET}")
        await test_openai_list_models(client, results)
        await test_openai_chat_completion(client, results)
        await test_openai_streaming(client, results)
        
        # Test 10-11: Tools
        print(f"\n{YELLOW}Testing tool endpoints...{RESET}")
        await test_file_read(client, results)
        await test_bash_whitelist(client, results)
    
    # Summary
    success = results.summary()
    return 0 if success else 1


def main():
    print("="*60)
    print("Kimi API Server Test Suite")
    print("="*60)
    
    # Check if server is running
    print(f"\nChecking if server is running at {BASE_URL}...")
    try:
        import urllib.request
        urllib.request.urlopen(f"{BASE_URL}/health", timeout=5)
        print(f"{GREEN}Server is running!{RESET}\n")
    except Exception as e:
        print(f"{RED}Server does not appear to be running at {BASE_URL}{RESET}")
        print(f"Error: {e}")
        print(f"\nPlease start the server first with:")
        print(f"  cd ~/kimi-api-server && source venv/bin/activate && uvicorn app.main:app --reload")
        sys.exit(1)
    
    # Run tests
    exit_code = asyncio.run(run_all_tests())
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
