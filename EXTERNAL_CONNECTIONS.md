# Connecting to Kimi API from External Sources

This guide explains how to connect to your Kimi API server from external websites, servers, and applications.

## 🔗 Public Endpoint

```
https://kimi.oj.ax
```

## ✅ Verify Connection

Test if the API is accessible:

```bash
# Health check (no authentication required)
curl https://kimi.oj.ax/health

# Expected response:
# {"status":"ok","default_model":"kimi-for-coding","max_concurrent":3}
```

If you get a response, your API is live and ready to use!

---

## 🚀 Quick Start

### 1. Test with cURL

```bash
# Replace with your actual API token from .env file
API_TOKEN="your-api-secret-token"

# Simple chat request
curl -X POST https://kimi.oj.ax/v1/chat/completions \
  -H "Authorization: Bearer $API_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gpt-4o",
    "messages": [{"role": "user", "content": "Hello!"}]
  }'
```

### 2. Expected Response

```json
{
  "id": "chatcmpl-...",
  "object": "chat.completion",
  "created": 1234567890,
  "model": "kimi-for-coding",
  "choices": [{
    "index": 0,
    "message": {
      "role": "assistant",
      "content": "Hello! How can I help you today?"
    },
    "finish_reason": "stop"
  }]
}
```

---

## 🔑 Authentication

All API endpoints (except `/health` and `/diagnostics`) require authentication via the `Authorization` header:

```
Authorization: Bearer YOUR_API_SECRET_TOKEN
```

Get your token from the `.env` file:
```bash
cat /home/gslee/kimi-api-server/.env | grep API_SECRET_TOKEN
```

## 🔑 Authentication

All API endpoints (except `/health` and `/diagnostics`) require authentication via the `Authorization` header:

```
Authorization: Bearer YOUR_API_SECRET_TOKEN
```

Get your token from the `.env` file:
```bash
cat /home/gslee/kimi-api-server/.env | grep API_SECRET_TOKEN
```

---

## 🌐 Browser/JavaScript (Fetch API)

### Basic Chat Completion

```javascript
const API_URL = 'https://kimi.oj.ax';
const API_TOKEN = 'your-api-secret-token';

async function chatWithKimi(message) {
  const response = await fetch(`${API_URL}/v1/chat/completions`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${API_TOKEN}`
    },
    body: JSON.stringify({
      model: 'gpt-4o',
      messages: [
        { role: 'user', content: message }
      ]
    })
  });

  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`);
  }

  const data = await response.json();
  return data.choices[0].message.content;
}

// Usage
chatWithKimi('Hello, how are you?')
  .then(reply => console.log(reply))
  .catch(error => console.error('Error:', error));
```

### Streaming Response (Real-time)

```javascript
async function streamChat(message, onChunk) {
  const response = await fetch(`${API_URL}/v1/chat/completions`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${API_TOKEN}`
    },
    body: JSON.stringify({
      model: 'gpt-4o',
      messages: [{ role: 'user', content: message }],
      stream: true
    })
  });

  const reader = response.body.getReader();
  const decoder = new TextDecoder();

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    const chunk = decoder.decode(value);
    const lines = chunk.split('\n');

    for (const line of lines) {
      if (line.startsWith('data: ')) {
        const data = line.slice(6);
        if (data === '[DONE]') return;
        
        try {
          const parsed = JSON.parse(data);
          const content = parsed.choices?.[0]?.delta?.content;
          if (content) onChunk(content);
        } catch (e) {
          // Ignore invalid JSON
        }
      }
    }
  }
}

// Usage with streaming
streamChat(
  'Tell me a story',
  (chunk) => {
    document.getElementById('output').textContent += chunk;
  }
);
```

---

## 🐍 Python

### Using OpenAI SDK (Recommended)

```python
from openai import OpenAI

client = OpenAI(
    base_url="https://kimi.oj.ax",
    api_key="your-api-secret-token"
)

# Non-streaming
response = client.chat.completions.create(
    model="gpt-4o",
    messages=[{"role": "user", "content": "Hello!"}]
)
print(response.choices[0].message.content)

# Streaming
for chunk in client.chat.completions.create(
    model="gpt-4o",
    messages=[{"role": "user", "content": "Hello!"}],
    stream=True
):
    if chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="")
```

### Using Requests (Native API)

```python
import requests

API_URL = "https://kimi.oj.ax"
API_TOKEN = "your-api-secret-token"
headers = {
    "Authorization": f"Bearer {API_TOKEN}",
    "Content-Type": "application/json"
}

# Health check (no auth needed)
response = requests.get(f"{API_URL}/health")
print(response.json())

# Native chat endpoint
response = requests.post(
    f"{API_URL}/api/chat",
    headers=headers,
    json={"prompt": "Hello!", "model": "kimi-for-coding"}
)
print(response.json()["response"])

# Code generation
response = requests.post(
    f"{API_URL}/api/code",
    headers=headers,
    json={"prompt": "Write a Python function to calculate fibonacci"}
)
print(response.json()["response"])
```

---

## 🐘 PHP

```php
<?php
$API_URL = 'https://kimi.oj.ax';
$API_TOKEN = 'your-api-secret-token';

// Using cURL
$ch = curl_init("$API_URL/v1/chat/completions");

$data = [
    'model' => 'gpt-4o',
    'messages' => [
        ['role' => 'user', 'content' => 'Hello!']
    ]
];

curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
curl_setopt($ch, CURLOPT_POST, true);
curl_setopt($ch, CURLOPT_POSTFIELDS, json_encode($data));
curl_setopt($ch, CURLOPT_HTTPHEADER, [
    'Content-Type: application/json',
    "Authorization: Bearer $API_TOKEN"
]);

$response = curl_exec($ch);
$httpCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
curl_close($ch);

if ($httpCode === 200) {
    $result = json_decode($response, true);
    echo $result['choices'][0]['message']['content'];
} else {
    echo "Error: HTTP $httpCode";
}
?>
```

---

## 🦀 cURL (Command Line)

```bash
# Set your token
API_TOKEN="your-api-secret-token"

# Health check
curl https://kimi.oj.ax/health

# Chat completion
curl -X POST https://kimi.oj.ax/v1/chat/completions \
  -H "Authorization: Bearer $API_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gpt-4o",
    "messages": [{"role": "user", "content": "Hello!"}]
  }'

# Streaming response
curl -X POST https://kimi.oj.ax/v1/chat/completions \
  -H "Authorization: Bearer $API_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gpt-4o",
    "messages": [{"role": "user", "content": "Hello!"}],
    "stream": true
  }'
```

---

## 🟢 Node.js (Backend)

```javascript
const axios = require('axios');

const API_URL = 'https://kimi.oj.ax';
const API_TOKEN = 'your-api-secret-token';

async function chat(message) {
  try {
    const response = await axios.post(
      `${API_URL}/v1/chat/completions`,
      {
        model: 'gpt-4o',
        messages: [{ role: 'user', content: message }]
      },
      {
        headers: {
          'Authorization': `Bearer ${API_TOKEN}`,
          'Content-Type': 'application/json'
        }
      }
    );
    return response.data.choices[0].message.content;
  } catch (error) {
    console.error('API Error:', error.response?.data || error.message);
    throw error;
  }
}

// Usage
chat('Hello!').then(reply => console.log(reply));
```

---

## 🚀 Example: Simple Web Chat Widget

```html
<!DOCTYPE html>
<html>
<head>
  <title>Kimi Chat</title>
  <style>
    #chat { border: 1px solid #ccc; height: 300px; overflow-y: auto; padding: 10px; }
    .user { color: blue; margin: 5px 0; }
    .assistant { color: green; margin: 5px 0; }
  </style>
</head>
<body>
  <div id="chat"></div>
  <input type="text" id="input" placeholder="Type a message...">
  <button onclick="sendMessage()">Send</button>

  <script>
    const API_URL = 'https://kimi.oj.ax';
    const API_TOKEN = 'your-api-secret-token'; // In production, use a backend proxy!

    async function sendMessage() {
      const input = document.getElementById('input');
      const chat = document.getElementById('chat');
      const message = input.value;
      
      // Add user message
      chat.innerHTML += `<div class="user">You: ${message}</div>`;
      input.value = '';
      
      // Get AI response
      const response = await fetch(`${API_URL}/v1/chat/completions`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${API_TOKEN}`
        },
        body: JSON.stringify({
          model: 'gpt-4o',
          messages: [{ role: 'user', content: message }]
        })
      });
      
      const data = await response.json();
      const reply = data.choices[0].message.content;
      
      chat.innerHTML += `<div class="assistant">Kimi: ${reply}</div>`;
      chat.scrollTop = chat.scrollHeight;
    }
  </script>
</body>
</html>
```

---

## 🔒 Security Best Practices

### ⚠️ Important: Never expose your API token in client-side code!

For production websites, use a **backend proxy**:

```
┌──────────────┐     ┌─────────────────┐     ┌─────────────┐
│   Browser    │────▶│  Your Backend   │────▶│  Kimi API   │
│  (no token)  │◄────│  (has token)    │◄────│ (protected) │
└──────────────┘     └─────────────────┘     └─────────────┘
```

### Backend Proxy Example (Node.js/Express)

```javascript
const express = require('express');
const axios = require('axios');

const app = express();
app.use(express.json());

// Proxy endpoint - token is hidden on server
app.post('/api/chat', async (req, res) => {
  try {
    const response = await axios.post(
      'https://kimi.oj.ax/v1/chat/completions',
      {
        model: 'gpt-4o',
        messages: req.body.messages
      },
      {
        headers: {
          'Authorization': `Bearer ${process.env.KIMI_API_TOKEN}`,
          'Content-Type': 'application/json'
        }
      }
    );
    res.json(response.data);
  } catch (error) {
    res.status(500).json({ error: error.message });
  }
});

app.listen(3000);
```

---

## 🌐 CORS Configuration

The API currently allows all origins (`*`):

```python
# app/main.py
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Change this for production!
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### For production, restrict to your domain:

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://yourwebsite.com",
        "https://www.yourwebsite.com"
    ],
    allow_credentials=True,
    allow_methods=["POST", "GET"],
    allow_headers=["Authorization", "Content-Type"],
)
```

---

## 📊 Rate Limiting

Consider implementing rate limiting on your backend proxy:

```javascript
const rateLimit = require('express-rate-limit');

const limiter = rateLimit({
  windowMs: 15 * 60 * 1000, // 15 minutes
  max: 100 // limit each IP to 100 requests per windowMs
});

app.use('/api/', limiter);
```

---

## 🌩️ Cloudflare Tunnel Notes

When running the Cloudflare Tunnel (`cloudflared`), you may see these **warnings** (not errors):

### Common Warnings (Safe to Ignore)

| Warning | Meaning | Impact |
|---------|---------|--------|
| `ping_group_range` | ICMP ping tests disabled | ❌ None - not needed for HTTP API |
| `UDP buffer size` | Network buffer could be larger | ⚠️ Minor - can optimize later |
| `cloudflared will not automatically update` | Package manager handles updates | ❌ None |

### Example Tunnel Output

```
INF Starting tunnel tunnelID=545f115a-...
INF Registered tunnel connection connIndex=0 connection=... ip=198.41.192.227
WRN The user running cloudflared process has a GID (group ID) that is not within ping_group_range
WRN ICMP proxy feature is disabled
```

✅ **These are normal startup messages.** As long as you see `Registered tunnel connection`, the tunnel is working.

### Verify Tunnel Status

```bash
# Check if tunnel is running
ps aux | grep cloudflared

# Check DNS is configured
curl https://kimi.oj.ax/health
```

---

## 🔍 Troubleshooting

### 530 Error (Cloudflare)
```
HTTP 530
```
**Cause:** Cloudflare Tunnel is not running  
**Fix:**
```bash
# Start the tunnel
cd /home/gslee/kimi-api-server
./cloudflared/start-all.sh

# Or manually:
cloudflared tunnel --config cloudflared/config.yml run <TUNNEL_ID>
```

### CORS Errors
```
Access to fetch at 'https://kimi.oj.ax/...' from origin '...' has been blocked by CORS policy
```
- ✅ Check that CORS middleware is properly configured
- ✅ Verify the `Origin` header is being sent
- ✅ Check Cloudflare firewall rules

### 401 Unauthorized
- ✅ Verify your API token is correct
- ✅ Check the `Authorization: Bearer TOKEN` format
- ✅ Ensure token hasn't expired/changed

### 530 Error (Cloudflare)
- ✅ The Cloudflare Tunnel is not running
- ✅ Run `./cloudflared/start-all.sh` on the server

### Connection Timeout
- ✅ Server might be overloaded
- ✅ Check server health: `curl https://kimi.oj.ax/health`
- ✅ AI responses take time; increase timeout for chat endpoints

---

## 📚 API Reference

| Endpoint | Method | Auth | Description | Avg Response Time |
|----------|--------|------|-------------|-------------------|
| `/health` | GET | No | Health check | ~100ms |
| `/diagnostics` | GET | No | Server diagnostics | ~100ms |
| `/v1/models` | GET | Yes | List available models | ~100ms |
| `/v1/chat/completions` | POST | Yes | OpenAI-compatible chat | 3-5s |
| `/api/chat` | POST | Yes | Native chat API | 3-5s |
| `/api/code` | POST | Yes | Code generation | 3-10s |
| `/api/analyze` | POST | Yes | Document analysis | 5-15s |

### Latency Expectations

From external sources via Cloudflare Tunnel:
- **Simple requests** (`/health`, `/diagnostics`): ~90-200ms
- **AI chat requests**: 3-5 seconds (normal for LLM inference)
- **First byte**: May take longer due to TLS handshake

---

## ⚡ Performance Optimization

### 1. Connection Keep-Alive

Reuse connections for multiple requests:

```javascript
// JavaScript - reuse fetch with keepalive
const controller = new AbortController();
fetch(url, {
  keepalive: true,
  signal: controller.signal
});
```

```python
# Python - use session
import requests
session = requests.Session()
session.headers.update({"Authorization": f"Bearer {TOKEN}"})
# Reuse session for multiple requests
```

### 2. Timeout Settings

Set appropriate timeouts based on endpoint:

```javascript
// Simple endpoints: 5 seconds
fetch(url, { signal: AbortSignal.timeout(5000) })

// Chat endpoints: 60 seconds
fetch(url, { signal: AbortSignal.timeout(60000) })
```

### 3. Retry Strategy

Implement exponential backoff:

```javascript
async function fetchWithRetry(url, options, maxRetries = 3) {
  for (let i = 0; i < maxRetries; i++) {
    try {
      const response = await fetch(url, options);
      if (response.ok) return response;
    } catch (error) {
      if (i === maxRetries - 1) throw error;
      await new Promise(r => setTimeout(r, 1000 * Math.pow(2, i)));
    }
  }
}
```

---

## 🧪 Testing Your Connection

Use the included test script to verify link quality:

```bash
cd /home/gslee/kimi-api-server
source venv/bin/activate

# Test public endpoint
python test_link_quality.py https://kimi.oj.ax

# Test local endpoint
python test_link_quality.py http://localhost:8000
```

### Interpreting Results

```
Grade: A+ (Score: 95-100) - Excellent connection
Grade: B   (Score: 75-85)  - Good, minor issues
Grade: C   (Score: 55-70)  - Fair, high latency from AI calls (normal)
Grade: F   (Score: <50)    - Poor, check tunnel status
```

**Note:** The grade may be lower (C-range) due to AI chat latency (3-5s). This is normal and expected for LLM APIs.

---

## 💡 Tips

1. **Use streaming** for better UX in chat interfaces
2. **Implement retries** with exponential backoff
3. **Cache responses** when appropriate
4. **Monitor usage** via diagnostics endpoint
5. **Set appropriate timeouts** (30s+ for AI responses)
