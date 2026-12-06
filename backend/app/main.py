from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import athletes, auth, health
from app.core.config import get_settings
from app.core.db import create_pool


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:

    # Load and validate config
    settings = get_settings()

    # Construct the pool
    pool = create_pool(settings.database_url.get_secret_value())
    pool.open(wait=True)

    # Attach pool to fast api state
    app.state.db_pool = pool

    try:
        yield
    finally:
        pool.close()


app = FastAPI(title="Paceon Running API", lifespan=lifespan)
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(athletes.router)
