import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import ensure_indexes, get_client
from app.errors import register_error_handlers
from app.routers import auth, chat, documents, enquiries, stats

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_client().admin.command("ping")
    ensure_indexes()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Counsellor Assist", version="1.0.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_error_handlers(app)
    app.include_router(auth.router)
    app.include_router(documents.router)
    app.include_router(chat.router)
    app.include_router(enquiries.router)
    app.include_router(stats.router)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    return app


app = create_app()
logging.basicConfig(level=logging.INFO)
logger.info("Counsellor Assist API ready")
