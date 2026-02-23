# Kimi API Server

A FastAPI-based server that wraps the [Kimi CLI](https://github.com/moonshotai/kimi-cli) and exposes it as an **OpenAI-compatible API**, along with a native REST API and MCP (Model Context Protocol) server.

This is the Kimi equivalent of `claude-api-server`, providing the same interface but powered by Moonshot AI's Kimi CLI.

## Features

### 1. OpenAI-Compatible API (`/v1/chat/completions`)
- Drop-in replacement for OpenAI's chat completions API
- Supports streaming responses (`stream: true`)
- Supports tool calling (function calling)
- Model aliases map OpenAI model names to Kimi models:
  - `gpt-4o`, `gpt-4`, `gpt-4-turbo` → Kimi for Coding
  - `gpt-4o-mini`, `gpt-3.5-turbo` → Kimi for Coding

### 2. Native REST API (`/api/*`)
- `POST /api/chat` - General-purpose AI chat
- `POST /api/code` - Code generation/analysis
- `POST /api/analyze` - Document analysis with optional context files
- `GET /api/models` - List available models
- `POST /api/tools/file-read` - Read files from allowed paths
- `POST /api/tools/bash` - Execute whitelisted shell commands

### 3. MCP Server (Model Context Protocol)
- Exposes AI capabilities via the MCP protocol at `/mcp`
- Allows integration with MCP-compatible clients

### 4. Dual Backend Support
- **Kimi CLI** - Primary backend using Moonshot AI's Kimi models
- **Ollama** - Fallback backend for local models via `ollama/` prefix

## Prerequisites

- Python 3.10+
- Kimi CLI installed: `pip install kimi-cli` and logged in
- (Optional) Ollama for local model support

## Installation

```bash
cd ~/kimi-api-server

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

## Configuration

Edit `.env` file:

```env
API_SECRET_TOKEN=your-secure-token-here
KIMI_CLI_PATH=/home/gslee/.local/bin/kimi
DEFAULT_MODEL=kimi-for-coding
MAX_CONCURRENT=3
REQUEST_TIMEOUT=300
ALLOWED_PATHS=/home/gslee
OLLAMA_BASE_URL=http://localhost:11434
```

## Usage

### Start the server (local)

```bash
cd ~/kimi-api-server
source venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Expose via Cloudflare Tunnel (public)

The server can be exposed publicly via `https://kimi.oj.ax` using Cloudflare Tunnel:

```bash
# One-time setup
./cloudflared/setup-tunnel.sh

# Start both API server and tunnel
./cloudflared/start-all.sh
```

See [cloudflared/README.md](cloudflared/README.md) for detailed setup instructions.

### Health check

```bash
curl http://localhost:8000/health
```

### Native API

```bash
# Chat
curl -X POST http://localhost:8000/api/chat \
  -H "Authorization: Bearer $API_SECRET_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Hello, how are you?"}'

# With specific model
curl -X POST http://localhost:8000/api/chat \
  -H "Authorization: Bearer $API_SECRET_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Explain Python", "model": "kimi-for-coding"}'
```

### OpenAI-Compatible API

```bash
# Chat completion
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer $API_SECRET_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gpt-4o",
    "messages": [{"role": "user", "content": "Hello!"}]
  }'

# Streaming
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer $API_SECRET_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gpt-4o",
    "messages": [{"role": "user", "content": "Hello!"}],
    "stream": true
  }'

# List models
curl http://localhost:8000/v1/models \
  -H "Authorization: Bearer $API_SECRET_TOKEN"
```

### Using with OpenAI Python SDK

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:8000",
    api_key="your-api-secret-token"
)

response = client.chat.completions.create(
    model="gpt-4o",
    messages=[{"role": "user", "content": "Hello!"}]
)
print(response.choices[0].message.content)
```

### Using the public endpoint (kimi.oj.ax)

Once the Cloudflare Tunnel is running:

```bash
# Health check
curl https://kimi.oj.ax/health

# Chat completion
curl -X POST https://kimi.oj.ax/v1/chat/completions \
  -H "Authorization: Bearer your-api-secret-token" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gpt-4o",
    "messages": [{"role": "user", "content": "Hello!"}]
  }'
```

```python
from openai import OpenAI

client = OpenAI(
    base_url="https://kimi.oj.ax",
    api_key="your-api-secret-token"
)

response = client.chat.completions.create(
    model="gpt-4o",
    messages=[{"role": "user", "content": "Hello!"}]
)
print(response.choices[0].message.content)
```

## Architecture

```
┌─────────────────┐     ┌─────────────────────┐     ┌─────────────────┐
│   API Clients   │────▶│  kimi-api-server    │────▶│   Kimi CLI      │
│ (OpenAI format) │     │  (FastAPI + MCP)    │     │  (Moonshot AI)  │
└─────────────────┘     └─────────────────────┘     └─────────────────┘
                                │
                                └──────────────────▶  Ollama (local)
```

## Differences from claude-api-server

| Feature | claude-api-server | kimi-api-server |
|---------|------------------|-----------------|
| CLI Path | `claude` | `kimi` |
| Models | opus, sonnet, haiku | kimi-for-coding |
| Output Format | `json` / `stream-json` | `stream-json` |
| Tool Mode | `--allowedTools` | Kimi handles tools internally |

## License

MIT
