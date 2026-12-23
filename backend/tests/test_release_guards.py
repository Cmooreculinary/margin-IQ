"""Regression checks for the same-origin production container."""
import importlib

import pytest
from httpx import ASGITransport, AsyncClient

from app.config import settings
from app.seed import demo


@pytest.mark.asyncio
async def test_known_demo_credential_disabled_in_production(db, monkeypatch):
    from app.main import app

    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "seed_demo", False)
    await demo.seed(db)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/tenant", headers={"Authorization": f"Bearer {demo.DEMO_TENANT_TOKEN}"})
        assert response.status_code == 401


@pytest.mark.asyncio
async def test_production_seed_requires_private_credential(db, monkeypatch):
    from app.main import app, lifespan

    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "seed_demo", True)
    monkeypatch.setattr(settings, "demo_tenant_token", "demo-tenant-token")
    with pytest.raises(RuntimeError, match="DEMO_TENANT_TOKEN"):
        async with lifespan(app):
            pass


@pytest.mark.asyncio
async def test_explicit_demo_auth_and_no_credential_in_logs(db, monkeypatch, capsys):
    from app.main import app, lifespan

    value = "synthetic-private-test-value"
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "seed_demo", True)
    monkeypatch.setattr(settings, "demo_tenant_token", value)
    monkeypatch.setattr(demo, "DEMO_TENANT_TOKEN", value)
    async with lifespan(app):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/tenant", headers={"Authorization": f"Bearer {value}"})
            assert response.status_code == 200
    await demo._main()
    assert value not in capsys.readouterr().out


@pytest.mark.asyncio
async def test_portal_and_api_share_origin_without_masking_api_errors(db, monkeypatch, tmp_path):
    from app import main

    static = tmp_path / "static"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text("portal")
    (static / "assets" / "main.js").write_text("module")
    with monkeypatch.context() as context:
        context.setenv("STATIC_DIR", str(static))
        app = importlib.reload(main).app
        try:
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                assert (await client.get("/items")).text == "portal"
                assert (await client.get("/assets/main.js")).text == "module"
                assert (await client.get("/health")).json()["status"] == "ok"
                assert (await client.get("/api/tenant")).status_code == 401
                assert (await client.get("/api/not-a-route")).status_code == 404
        finally:
            context.undo()
            importlib.reload(main)
