# Connecting to Kimi API from External Sources

This guide explains how to connect to your Kimi API server from external websites, servers, and applications.

## 🔗 Public Endpoint

Once the Cloudflare Tunnel is running:

```
https://kimi.oj.ax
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

## 🔍 Troubleshooting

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

| Endpoint | Method | Auth | Description |
|----------|--------|------|-------------|
| `/health` | GET | No | Health check |
| `/diagnostics` | GET | No | Server diagnostics |
| `/v1/models` | GET | Yes | List available models |
| `/v1/chat/completions` | POST | Yes | OpenAI-compatible chat |
| `/api/chat` | POST | Yes | Native chat API |
| `/api/code` | POST | Yes | Code generation |
| `/api/analyze` | POST | Yes | Document analysis |

---

## 💡 Tips

1. **Use streaming** for better UX in chat interfaces
2. **Implement retries** with exponential backoff
3. **Cache responses** when appropriate
4. **Monitor usage** via diagnostics endpoint
5. **Set appropriate timeouts** (30s+ for AI responses)
