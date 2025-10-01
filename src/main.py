import asyncio
import logging
import logging.config
from contextlib import asynccontextmanager
from typing import Dict, Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.core.config import get_settings
from src.core.database import init_db, close_db
from src.core.middleware import RequestIdMiddleware, TimingMiddleware, setup_cors
from src.core.exceptions import BaseAPIException
from src.orders.router import router as orders_router
from src.orders.tasks import start_background_workers, stop_background_workers

# Configure logging from file
logging.config.fileConfig('logging.ini', disable_existing_loggers=False)
logger = logging.getLogger(__name__)

settings = get_settings()
background_tasks = []


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up...")
    
    await init_db()
    
    global background_tasks
    background_tasks = await start_background_workers()
    
    yield
    
    logger.info("Shutting down...")
    await stop_background_workers(background_tasks)
    await close_db()


app_configs: Dict[str, Any] = {
    "title": settings.project_name,
    "version": settings.version,
    "lifespan": lifespan,
}

app = FastAPI(**app_configs)

app.add_middleware(RequestIdMiddleware)
app.add_middleware(TimingMiddleware)
setup_cors(app)

app.include_router(orders_router, prefix=settings.api_v1_str)


@app.exception_handler(BaseAPIException)
async def base_api_exception_handler(request: Request, exc: BaseAPIException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "status_code": exc.status_code
        },
        headers=exc.headers
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = []
    for error in exc.errors():
        errors.append({
            "field": ".".join(str(loc) for loc in error["loc"][1:]),
            "message": error["msg"],
            "type": error["type"]
        })
    
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Validation error",
            "errors": errors
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    
    if settings.debug:
        detail = str(exc)
    else:
        detail = "Internal server error"
    
    return JSONResponse(
        status_code=500,
        content={
            "detail": detail,
            "status_code": 500
        }
    )


@app.get("/", tags=["root"])
async def root():
    return {
        "message": f"Welcome to {settings.project_name}",
        "version": settings.version,
        "docs": f"{settings.api_v1_str}/docs"
    }


@app.get("/health", tags=["health"])
async def health_check():
    return {
        "status": "healthy",
        "version": settings.version,
        "environment": settings.environment
    }


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "src.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug
    )