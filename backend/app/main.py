import os
from contextlib import asynccontextmanager
from decimal import Decimal
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from app.api.v1.router import api_router
from app.config import settings
from app.database import AsyncSessionLocal, Base, async_engine
from app.models.ai import AIProviderConfiguration


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure storage directories exist
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    os.makedirs(settings.GENERATED_DIR, exist_ok=True)
    
    # Auto-create tables if running in SQLite or testing mode
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Auto-seed initial Mock AI provider if no provider configurations exist
    try:
        async with AsyncSessionLocal() as session:
            res = await session.execute(select(AIProviderConfiguration.id))
            if not res.scalars().first():
                mock_config = AIProviderConfiguration(
                    provider_name="mock",
                    model_name="mock-deterministic-v1",
                    is_active=True,
                    is_default=True,
                    encrypted_api_key=None,
                    api_base_url=None,
                    max_tokens=4096,
                    temperature=Decimal("0.20"),
                    cost_per_1k_input_tokens=Decimal("0.00"),
                    cost_per_1k_output_tokens=Decimal("0.00"),
                )
                session.add(mock_config)
                await session.commit()
    except Exception as e:
        # Ignore seeding errors during test runs or if already seeded
        pass
    
    yield
    
    # Clean up database engine on shutdown
    await async_engine.dispose()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Intelligent University Assignment Assistant with Multi-Agent Independent Verification & Cryptographic Approval.",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API routers
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/", tags=["Root"])
async def root():
    return {
        "message": "Welcome to UniMate AI API",
        "version": settings.VERSION,
        "docs": "/api/docs",
        "health": f"{settings.API_V1_STR}/health"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
