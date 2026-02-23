#!/bin/bash
# Setup script for Cloudflare Tunnel
# This script authenticates cloudflared and creates a tunnel for kimi.oj.ax

set -e

TUNNEL_NAME="kimi-api-server"
DOMAIN="kimi.oj.ax"

echo "========================================"
echo "Cloudflare Tunnel Setup for Kimi API"
echo "========================================"
echo ""
echo "This script will:"
echo "1. Authenticate cloudflared with your Cloudflare account"
echo "2. Create a tunnel named '$TUNNEL_NAME'"
echo "3. Configure DNS for $DOMAIN"
echo ""
echo "You'll need to login to Cloudflare in your browser."
echo ""
read -p "Press Enter to continue..."

# Step 1: Authenticate
echo ""
echo "Step 1: Authenticating with Cloudflare..."
if [ ! -f "$HOME/.cloudflared/cert.pem" ]; then
    cloudflared tunnel login
else
    echo "Already authenticated (cert.pem exists)"
fi

# Step 2: Create tunnel
echo ""
echo "Step 2: Creating tunnel '$TUNNEL_NAME'..."
TUNNEL_OUTPUT=$(cloudflared tunnel create "$TUNNEL_NAME" 2>&1 || true)
echo "$TUNNEL_OUTPUT"

# Extract tunnel ID
TUNNEL_ID=$(echo "$TUNNEL_OUTPUT" | grep -oP '[a-f0-9-]{36}' | tail -1)

if [ -z "$TUNNEL_ID" ]; then
    # Try to get existing tunnel ID
    TUNNEL_ID=$(cloudflared tunnel list | grep "$TUNNEL_NAME" | awk '{print $1}')
fi

if [ -z "$TUNNEL_ID" ]; then
    echo "ERROR: Could not create or find tunnel '$TUNNEL_NAME'"
    exit 1
fi

echo "Tunnel ID: $TUNNEL_ID"

# Step 3: Create/update config.yml
echo ""
echo "Step 3: Updating config.yml with tunnel ID..."
CONFIG_FILE="/home/gslee/kimi-api-server/cloudflared/config.yml"

sed -i "s/tunnel: <TUNNEL_ID>/tunnel: $TUNNEL_ID/g" "$CONFIG_FILE"
sed -i "s|<TUNNEL_ID>|$TUNNEL_ID|g" "$CONFIG_FILE"

echo "Config updated at: $CONFIG_FILE"

# Step 4: Create DNS route
echo ""
echo "Step 4: Creating DNS route for $DOMAIN..."
cloudflared tunnel route dns "$TUNNEL_ID" "$DOMAIN" || echo "DNS route may already exist"

echo ""
echo "========================================"
echo "Setup complete!"
echo "========================================"
echo ""
echo "Tunnel ID: $TUNNEL_ID"
echo "Domain: $DOMAIN"
echo ""
echo "To start the tunnel, run:"
echo "  cloudflared tunnel run $TUNNEL_ID"
echo ""
echo "Or use the start-all.sh script to start both the API server and tunnel:"
echo "  ./cloudflared/start-all.sh"
