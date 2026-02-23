#!/bin/bash
# Start both the Kimi API server and Cloudflare Tunnel

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
TUNNEL_ID=$(grep "^tunnel:" "$SCRIPT_DIR/config.yml" | awk '{print $2}')

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Check if tunnel ID is configured
if [ "$TUNNEL_ID" = "<TUNNEL_ID>" ] || [ -z "$TUNNEL_ID" ]; then
    echo -e "${RED}ERROR: Tunnel not configured yet!${NC}"
    echo "Please run setup-tunnel.sh first:"
    echo "  ./cloudflared/setup-tunnel.sh"
    exit 1
fi

# Check if virtual environment exists
if [ ! -d "$PROJECT_DIR/venv" ]; then
    echo -e "${RED}ERROR: Virtual environment not found at $PROJECT_DIR/venv${NC}"
    echo "Please set up the project first:"
    echo "  python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt"
    exit 1
fi

# Function to cleanup processes on exit
cleanup() {
    echo ""
    echo -e "${YELLOW}Shutting down services...${NC}"
    if [ -n "$API_PID" ]; then
        kill $API_PID 2>/dev/null || true
        echo "API server stopped"
    fi
    if [ -n "$TUNNEL_PID" ]; then
        kill $TUNNEL_PID 2>/dev/null || true
        echo "Cloudflare tunnel stopped"
    fi
    exit 0
}

trap cleanup SIGINT SIGTERM

echo "========================================"
echo "Starting Kimi API Server + Cloudflare Tunnel"
echo "========================================"
echo ""
echo -e "${GREEN}Tunnel ID:${NC} $TUNNEL_ID"
echo -e "${GREEN}Public URL:${NC} https://kimi.oj.ax"
echo -e "${GREEN}Local API:${NC} http://localhost:8000"
echo ""
echo "Press Ctrl+C to stop both services"
echo ""

# Start API server
echo -e "${YELLOW}Starting API server...${NC}"
cd "$PROJECT_DIR"
source venv/bin/activate
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 &
API_PID=$!

# Wait for API to be ready
echo "Waiting for API server to be ready..."
for i in {1..30}; do
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        echo -e "${GREEN}API server is ready!${NC}"
        break
    fi
    sleep 1
done

# Start Cloudflare tunnel
echo -e "${YELLOW}Starting Cloudflare tunnel...${NC}"
cloudflared tunnel --config "$SCRIPT_DIR/config.yml" run "$TUNNEL_ID" &
TUNNEL_PID=$!

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}All services are running!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "Public endpoint: ${GREEN}https://kimi.oj.ax${NC}"
echo -e "Health check:    ${GREEN}https://kimi.oj.ax/health${NC}"
echo ""
echo -e "API endpoints:"
echo -e "  - ${YELLOW}GET${NC}  https://kimi.oj.ax/health"
echo -e "  - ${YELLOW}GET${NC}  https://kimi.oj.ax/diagnostics"
echo -e "  - ${YELLOW}POST${NC} https://kimi.oj.ax/api/chat"
echo -e "  - ${Yellow}POST${NC} https://kimi.oj.ax/v1/chat/completions (OpenAI compatible)"
echo ""

# Wait for both processes
wait $API_PID $TUNNEL_PID
