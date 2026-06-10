from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from src.config import settings
from src.api import router as api_router
from loguru import logger

app = FastAPI(title="NovelForge AI API")

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)

@app.on_event("startup")
async def startup_event():
    logger.info("Starting up NovelForge AI API...")
    # Check if API Key is loaded correctly (for debugging/verification purposes)
    if settings.DASHSCOPE_API_KEY:
        logger.info("DASHSCOPE_API_KEY loaded successfully.")
    else:
        logger.warning("DASHSCOPE_API_KEY not found!")

@app.get("/")
async def root():
    return {
        "message": "Welcome to NovelForge AI API",
        "status": "running",
        "config_loaded": bool(settings.DASHSCOPE_API_KEY)
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "src.main:app",
        host=settings.BACKEND_HOST,
        port=settings.BACKEND_PORT,
        reload=settings.BACKEND_RELOAD,
    )
