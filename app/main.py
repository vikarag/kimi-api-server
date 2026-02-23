import logging
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import api
from app.services.diagnostics import diagnostics

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Kimi API Server",
    description="Kimi CLI as OpenAI-compatible API, REST API & MCP server",
    version="2.0.0",
)

# CORS middleware - allow all origins (configure for production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins. Change to specific domains in production.
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include REST API router
app.include_router(api.router)
app.include_router(api.openai_router)


# Health check (no auth)
@app.get("/health")
async def health():
    return {
        "status": "ok",
        "default_model": settings.default_model,
        "max_concurrent": settings.max_concurrent,
    }


# Request logging + diagnostics middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.monotonic()
    diagnostics.inc_active()
    try:
        response = await call_next(request)
    finally:
        diagnostics.dec_active()
    duration = int((time.monotonic() - start) * 1000)
    logger.info(
        "%s %s -> %d (%dms)",
        request.method,
        request.url.path,
        response.status_code,
        duration,
    )
    diagnostics.record(request.method, request.url.path, response.status_code, duration)
    return response


# Diagnostics endpoint (no auth — like /health)
@app.get("/diagnostics")
async def get_diagnostics():
    return diagnostics.analyze()


# Start diagnostics background task on startup
@app.on_event("startup")
async def start_diagnostics():
    diagnostics.start()


# Mount MCP endpoint (fastapi-mcp)
try:
    from fastapi_mcp import FastApiMCP

    mcp = FastApiMCP(
        app,
        name="kimi-gateway",
        description="Kimi AI gateway via MCP protocol",
        describe_all_responses=True,
    )
    mcp.mount()
    logger.info("MCP endpoint mounted at /mcp")
except ImportError:
    logger.warning("fastapi-mcp not installed — MCP endpoint disabled. pip install fastapi-mcp")
except Exception as e:
    logger.warning("Failed to mount MCP endpoint: %s", e)
