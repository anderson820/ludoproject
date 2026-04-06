from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import HTTPException as FastAPIHTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.api.routes import game, move, bot
from app.services.llm_router import LLMRouter
from app.services.mcp_client import MCPClient

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Ludo Game Backend API"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(game.router, prefix="/api/v1", tags=["game"])
app.include_router(move.router, prefix="/api/v1", tags=["move"])
app.include_router(bot.router, prefix="/api/v1", tags=["bot"])
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.exception_handler(404)
async def not_found_handler(request: Request, exc: FastAPIHTTPException):
    path = request.url.path

    if path.startswith("/api/"):
        return JSONResponse(
            status_code=404,
            content={
                "detail": "API route not found",
                "path": path,
                "hint": "Check /docs for available endpoints.",
            },
        )

    if path in {"/favicon.ico", "/robots.txt"}:
        return Response(status_code=204)

    return FileResponse(STATIC_DIR / "index.html")

@app.get("/")
async def root():
    return FileResponse(STATIC_DIR / "index.html")

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

@app.get("/health/full")
async def full_health_check():
    llm_router = LLMRouter()
    mcp_client = MCPClient()
    return {
        "status": "healthy",
        "llm": llm_router.get_config_status(),
        "mcp": await mcp_client.get_config(),
    }


@app.get("/{full_path:path}")
async def frontend_fallback(full_path: str):
    if full_path.startswith("api/"):
        return JSONResponse(
            status_code=404,
            content={
                "detail": "API route not found",
                "path": f"/{full_path}",
                "hint": "Check /docs for available endpoints.",
            },
        )
    if full_path in {"favicon.ico", "robots.txt"}:
        return Response(status_code=204)
    return FileResponse(STATIC_DIR / "index.html")
