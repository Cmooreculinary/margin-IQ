from datetime import datetime, timezone

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.seed.demo import PERIOD_START, PERIOD_END, POST_PERIOD_START, POST_PERIOD_END, seed

pytestmark = pytest.mark.asyncio


async def setup(db):
    tenant = await seed(db)
    params = dict(location_id=next(iter(tenant["location_ids"].values())),
                  period_start=PERIOD_START.isoformat(), period_end=PERIOD_END.isoformat())
    client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test",
                         headers={"Authorization": "Bearer " + tenant["api_token"]})
    return client, params, tenant["tenant_id"]


async def test_period_cannot_borrow_another_approval(db):
    client, params, _ = await setup(db)
    async with client:
        assert (await client.get("/api/items", params=params)).status_code == 200
        # Widen the window by one day, retaining the original rows.
        params["period_end"] = "2026-04-01T00:00:00Z"
        assert (await client.get("/api/items", params=params)).status_code == 409


@pytest.mark.parametrize("change", ["pmix", "exclusion", "reported"])
async def test_recheck_after_input_change(db, change):
    client, params, tenant = await setup(db)
    scope = dict(tenant_id=tenant, location_id=params["location_id"],
                 period_start=PERIOD_START, period_end=PERIOD_END)
    async with client:
        if change == "pmix":
            # Even when revenue is unchanged, the mix can change.
            response = await client.post("/api/ingestion/scan/commit", json={"records": [
                {"target": "pmix_row", "data": dict(**params, plu="comp", gross_revenue=0, units_sold=3)}
            ]})
            assert response.status_code == 200
        elif change == "exclusion":
            response = await client.post("/api/ingestion/menu-items/9001/exclude", params={"excluded": False})
            assert response.json()["matched"] > 0
        else:
            current = await db.financials.find_one(scope)
            revised = current["gross_sales"] * 1.01
            response = await client.post("/api/ingestion/financials", json=dict(
                **params, tenant_id=tenant, gross_sales=revised, food_cost_actual=20, labor_cost_actual=10,
            ))
            assert response.status_code == 200
        assert (await client.get("/api/items", params=params)).status_code == 409
        status = await client.get("/api/ingestion/reconciliation-status/" + params["location_id"], params=params)
        assert status.json()["status"] == "reconciliation_stale"
        result = await client.post("/api/ingestion/reconcile", params=params)
        assert result.status_code == 200
        if change == "reported":
            assert result.json()["reported_total"] == revised
        if change == "pmix":
            assert (await client.get("/api/items", params=params)).status_code == 200


async def test_zero_tolerance_is_respected(db):
    client, params, _ = await setup(db)
    async with client:
        result = await client.post("/api/ingestion/reconcile", params=dict(**params, tolerance_pct=0))
        assert not result.json()["passed"]
        assert (await client.get("/api/items", params=params)).status_code == 409


async def test_legacy_check_requires_fresh_run(db):
    client, params, tenant = await setup(db)
    await db.reconciliation_runs.insert_one(dict(
        tenant_id=tenant, location_id=params["location_id"], period_start=PERIOD_START,
        period_end=PERIOD_END, passed=True, run_at=datetime.now(timezone.utc),
    ))
    async with client:
        assert (await client.get("/api/items", params=params)).status_code == 409


async def test_seeded_periods_are_independent(db):
    client, params, tenant = await setup(db)
    async with client:
        for location in await db.locations.find({"tenant_id": tenant}).to_list(length=None):
            for start, end in [(PERIOD_START, PERIOD_END), (POST_PERIOD_START, POST_PERIOD_END)]:
                query = dict(location_id=location["_id"], period_start=start.isoformat(), period_end=end.isoformat())
                assert (await client.get("/api/items", params=query)).status_code == 200
