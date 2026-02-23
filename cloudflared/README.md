# Cloudflare Tunnel Setup for Kimi API Server

This directory contains the configuration and scripts to expose your Kimi API server to the internet via Cloudflare Tunnel (cloudflared) at `https://kimi.oj.ax`.

## What is Cloudflare Tunnel?

Cloudflare Tunnel provides a secure way to expose your local server to the internet without:
- Opening firewall ports
- Configuring reverse proxies
- Revealing your server's IP address

All traffic is routed through Cloudflare's network, providing DDoS protection and SSL termination.

## Prerequisites

- Cloudflare account with `oj.ax` domain added
- cloudflared installed (done via setup)
- Kimi API server configured and working locally

## Quick Start

### 1. Initial Setup (One-time)

Run the setup script to authenticate and create the tunnel:

```bash
./cloudflared/setup-tunnel.sh
```

This will:
- Authenticate cloudflared with your Cloudflare account (opens browser)
- Create a tunnel named `kimi-api-server`
- Configure DNS for `kimi.oj.ax`
- Update `config.yml` with your tunnel ID

### 2. Start Services

Run both the API server and tunnel:

```bash
./cloudflared/start-all.sh
```

Or manually:

```bash
# Terminal 1: Start API server
cd ~/kimi-api-server
source venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000

# Terminal 2: Start tunnel
cloudflared tunnel --config cloudflared/config.yml run <TUNNEL_ID>
```

### 3. Verify

```bash
# Check health
curl https://kimi.oj.ax/health

# Test API (replace with your actual token)
curl -X POST https://kimi.oj.ax/api/chat \
  -H "Authorization: Bearer your-api-secret-token" \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Hello!"}'
```

## Files

| File | Description |
|------|-------------|
| `config.yml` | Cloudflared tunnel configuration |
| `setup-tunnel.sh` | One-time setup script |
| `start-all.sh` | Start both API server and tunnel |
| `kimi-api.service` | systemd service file (optional) |

## systemd Service (Optional)

To run as a system service:

```bash
# Copy service file
sudo cp cloudflared/kimi-api.service /etc/systemd/system/

# Reload and enable
sudo systemctl daemon-reload
sudo systemctl enable kimi-api.service
sudo systemctl start kimi-api.service

# Check status
sudo systemctl status kimi-api.service
sudo journalctl -u kimi-api.service -f
```

## Managing the Tunnel

### List tunnels
```bash
cloudflared tunnel list
```

### Delete tunnel
```bash
cloudflared tunnel delete kimi-api-server
```

### View tunnel logs
```bash
cloudflared tunnel tail kimi-api-server
```

## Security Notes

1. **Keep your API token secret** - The tunnel exposes your API to the internet
2. **Use strong API_SECRET_TOKEN** in your `.env` file
3. **Cloudflare Access** (optional) - Add additional authentication via Cloudflare Access rules
4. **Rate limiting** - Consider adding rate limiting to your API

## Troubleshooting

### Tunnel won't connect
```bash
# Check if credentials exist
ls ~/.cloudflared/

# Re-authenticate
cloudflared tunnel login
```

### DNS not resolving
```bash
# Re-route DNS
cloudflared tunnel route dns <TUNNEL_ID> kimi.oj.ax
```

### Check tunnel status
```bash
cloudflared tunnel info <TUNNEL_ID>
```

## Resources

- [Cloudflare Tunnel Docs](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/)
- [cloudflared GitHub](https://github.com/cloudflare/cloudflared)
