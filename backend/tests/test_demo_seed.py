"""The template demo tenant must stand up a full-scale, fully fictional account:
every page has real computed data, and nothing in it belongs to a real client."""
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.seed.demo import (
    DEMO_TENANT_TOKEN,
    EXCLUDED_PLUS,
    PERIOD_END,
    PERIOD_START,
    TENANT_NAME,
    seed,
)
from app.seed.supply_sample import SUPPLIER_A, SUPPLIER_B, build_comparison_rows, seed_supply_sample
from app.services.menu_engineering import classify_quadrants
from app.services.pipeline import build_location_item_metrics

HEADERS = {"Authorization": f"Bearer {DEMO_TENANT_TOKEN}"}


@pytest.mark.asyncio
async def test_demo_seed_is_a_full_scale_demo(db):
    result = await seed(db)
    tenant_id = result["tenant_id"]
    location_ids = result["location_ids"]

    assert result["api_token"] == DEMO_TENANT_TOKEN
    assert set(location_ids) == {"PDX", "ATX", "BLD"}

    plan = await db.engagement_plans.find_one({"tenant_id": tenant_id})
    assert plan["brand_name"] == TENANT_NAME
    assert len(plan["timeline"]) == 5
    assert any("PMIX" in item for item in plan["data_requirements"])
    assert any(d["name"] == "Validation Deck" for d in plan["deliverables"])

    # Baseline + post period per location, all inside reconciliation tolerance
    # so the analysis gate is open the moment the app boots.
    recon_runs = await db.reconciliation_runs.find({"tenant_id": tenant_id}).to_list(length=None)
    assert len(recon_runs) == 6
    assert all(r["passed"] for r in recon_runs)

    fee_rows = await db.pmix_records.find(
        {"tenant_id": tenant_id, "location_id": location_ids["PDX"], "plu": "9001"}
    ).to_list(length=None)
    assert len(fee_rows) == 2
    assert "9001" in EXCLUDED_PLUS

    for code, location_id in location_ids.items():
        items = await build_location_item_metrics(
            db,
            tenant_id=tenant_id,
            location_id=location_id,
            period_start=PERIOD_START,
            period_end=PERIOD_END,
        )
        assert all(i.plu != "9001" for i in items), "non-F&B fee PLU must stay out of prime cost"
        assert any(i.is_food_cost_mirage for i in items), f"Expected at least one mirage item at {code}"
        assert len({q.quadrant for q in classify_quadrants(items)}) > 1

    recs = await db.recommendations.find({"tenant_id": tenant_id}).to_list(length=None)
    assert any(r["type"] == "price" for r in recs)
    assert any(r["type"] == "reengineer" for r in recs)


@pytest.mark.asyncio
async def test_seed_is_idempotent_and_refreshes_the_plan(db):
    first = await seed(db)
    second = await seed(db)

    assert second["tenant_id"] == first["tenant_id"]
    assert await db.tenants.count_documents({}) == 1
    assert await db.engagement_plans.count_documents({"tenant_id": first["tenant_id"]}) == 1


def test_supply_comparison_rows_are_computed_not_transcribed():
    rows = build_comparison_rows()
    assert len(rows) == 20

    for row in rows:
        a, b = row["supplier_a_dollar_per_unit"], row["supplier_b_dollar_per_unit"]
        assert a == pytest.approx(row["supplier_a_price"] / row["supplier_a_qty_in_unit"], abs=1e-4)
        assert b == pytest.approx(row["supplier_b_price"] / row["supplier_b_qty_in_unit"], abs=1e-4)

        if row["match_confidence"] == "Weak":
            # Not comparable spec-for-spec: no diff, no cheaper-supplier call.
            assert row["diff_dollar_per_unit"] is None
            assert row["cheaper_supplier"] == "Need review"
            continue

        assert row["diff_dollar_per_unit"] == pytest.approx(b - a, abs=1e-4)
        expected = "Tie" if a == b else (SUPPLIER_B if b < a else SUPPLIER_A)
        assert row["cheaper_supplier"] == expected

    confidences = {r["match_confidence"] for r in rows}
    assert confidences == {"High", "Review", "Weak"}


@pytest.mark.asyncio
async def test_tenant_context_and_supply_endpoints(db):
    result = await seed(db)
    await seed_supply_sample(db, result["tenant_id"])

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/tenant", headers=HEADERS)
        assert resp.status_code == 200
        ctx = resp.json()
        assert ctx["name"] == TENANT_NAME
        assert ctx["is_demo"] is True
        assert ctx["period"]["period_start"].startswith("2026-01-01")
        assert ctx["post_period"]["post_period_end"].startswith("2026-09-30")

        # Supplier names are data, not hardcoded copy.
        resp = await client.get("/api/supply/summary", headers=HEADERS)
        assert resp.status_code == 200
        summary = resp.json()
        assert summary["supplier_a"] == SUPPLIER_A
        assert summary["supplier_b"] == SUPPLIER_B
        assert summary["total_items"] == 20
        assert summary["needs_review"] == 2  # the two weak matches
        assert summary["illustrative_switching_savings"] > 0

        resp = await client.get("/api/supply/comparisons", headers=HEADERS, params={"trusted_only": True})
        assert resp.status_code == 200
        assert all(r["match_confidence"] in {"High", "Review"} for r in resp.json())

        resp = await client.get("/api/supply/catalog", headers=HEADERS)
        assert resp.status_code == 200
        assert len(resp.json()) == 20


@pytest.mark.asyncio
async def test_engagement_plan_endpoint(db):
    await seed(db)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/engagement/plan", headers=HEADERS)

    assert resp.status_code == 200
    payload = resp.json()
    assert payload["tenant"]["name"] == TENANT_NAME
    assert payload["plan"]["terms"]["project_fee"] == "TBD"
