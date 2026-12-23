from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.routers import (
    dashboard,
    drive,
    engagement,
    exports,
    ingestion,
    items,
    locations,
    recommendations,
    scan,
    supply,
    tenant,
    validation,
)

# Built frontend (copied in by the production Docker image). When present, this
# app serves the SPA too, so API + portal run as a single same-origin service.
STATIC_DIR = Path(os.environ.get("STATIC_DIR", "static"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.seed_demo:
        if settings.environment.lower() not in {"development", "test"} and (
            not settings.demo_tenant_token.strip() or settings.demo_tenant_token == "demo-tenant-token"
        ):
            raise RuntimeError("Set a private DEMO_TENANT_TOKEN for an isolated demo or disable SEED_DEMO.")
        from app.db import get_database, verify_database_connection
        from app.seed.demo import TENANT_NAME, TENANT_SLUG, seed
        from app.seed.supply_sample import seed_supply_sample

        await verify_database_connection()
        db = get_database()
        # Idempotent: add the demo tenant only when it is missing. This never
        # mutates an existing tenant, so a deployment carrying real client data
        # is unaffected even if SEED_DEMO is left on.
        if await db.tenants.count_documents({"slug": TENANT_SLUG}) == 0:
            result = await seed(db)
            print(f"Seeded {TENANT_NAME} demo tenant.", flush=True)
            tenant_id = result["tenant_id"]
        else:
            tenant_id = (await db.tenants.find_one({"slug": TENANT_SLUG}))["_id"]

        # Idempotent: (re)load Supply Agent sample data only when missing, so a
        # redeploy never clobbers rows an operator has since edited.
        if await db.supplier_price_comparisons.count_documents({"tenant_id": tenant_id}) == 0:
            counts = await seed_supply_sample(db, tenant_id)
            print(
                f"Seeded {counts['comparisons']} sample price comparison rows "
                f"and {counts['catalog']} sample catalog rows",
                flush=True,
            )
    yield


app = FastAPI(
    title="Margin IQ API",
    description="Menu profitability intelligence for multi-location F&B operators.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# All API routes live under /api so they can never collide with SPA client
# routes (e.g. GET /items the API vs. /items the portal page).
api = APIRouter(prefix="/api")
api.include_router(tenant.router)
api.include_router(locations.router)
api.include_router(ingestion.router)
api.include_router(scan.router)
api.include_router(drive.router)
api.include_router(items.router)
api.include_router(recommendations.router)
api.include_router(dashboard.router)
api.include_router(validation.router)
api.include_router(exports.router)
api.include_router(engagement.router)
api.include_router(supply.router)
app.include_router(api)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "margin-iq-api"}


if STATIC_DIR.is_dir():
    app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        """Serve the SPA for any non-API path. API routes are registered above,
        so they always win; this only catches client-side routes and /."""
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(404, "Unknown API route")
        root = STATIC_DIR.resolve()
        candidate = (root / full_path).resolve()
        if not candidate.is_relative_to(root):
            raise HTTPException(404, "Unknown portal path")
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(STATIC_DIR / "index.html")
