"""Template demo tenant -- entirely fictional sample data.

This is the dataset a fresh Margin IQ deployment boots with when SEED_DEMO=true.
Nothing here belongs to a real client: the brand (Rook & Roast), its three
locations, competitors, suppliers, and every number below are invented so the
whole product -- menu engineering, prime cost, recommendations, validation,
Supply Agent, engagement plan -- demos end to end with no client data anywhere
in the repo or the deployed database.

To stand the app up for a real company: leave SEED_DEMO=false, create the
tenant, and load its real data through the upload / Drive import paths.

Brand name, slug, and API token are env-overridable (DEMO_TENANT_NAME,
DEMO_TENANT_SLUG, DEMO_TENANT_TOKEN) so a sandbox can be labelled per
prospect without touching this file.

Run directly:
    python -m app.seed.demo
"""
from __future__ import annotations

import asyncio
import statistics
from datetime import datetime, timezone

from app.config import settings
from app.services.gate import reconciliation_inputs
from app.services.menu_engineering import classify_quadrants
from app.services.pipeline import build_location_item_metrics
from app.services.reconciliation import compute_pos_total, reconcile
from app.services.recommendations import generate_recommendations
from app.utils import new_id

TENANT_NAME = settings.demo_tenant_name
TENANT_SLUG = settings.demo_tenant_slug
DEMO_TENANT_TOKEN = settings.demo_tenant_token

# Baseline (analysis) period and the post-implementation period the validation
# engine measures against. The portal reads both off the tenant record, so
# changing them here is enough -- no frontend constant to keep in sync.
PERIOD_START = datetime(2026, 1, 1, tzinfo=timezone.utc)
PERIOD_END = datetime(2026, 3, 31, tzinfo=timezone.utc)
POST_PERIOD_START = datetime(2026, 7, 1, tzinfo=timezone.utc)
POST_PERIOD_END = datetime(2026, 9, 30, tzinfo=timezone.utc)

# The five plowhorse price recommendations are treated as "implemented" in the
# post period (+$0.25 realized), with a small elasticity dip on those items, so
# the validation bridge has a real price effect to separate from seasonality.
IMPLEMENTED_PRICE_BUMPS = {"2002": 0.25, "2003": 0.25, "3001": 0.25, "3003": 0.25, "3004": 0.25}
ELASTICITY_DIP = 0.98

SEASONS = [
    {"name": "Peak Season", "start_month": 11, "end_month": 4},
    {"name": "Summer Slow", "start_month": 5, "end_month": 10},
]

LOCATIONS = [
    {
        "code": "PDX",
        "name": "Riverside - Flagship",
        "address": "100 Sample St, Riverside, ST 00001",
        "sqft": 7500,
        "target_period_fnb_revenue": 675000,
        "post_season_factor": 0.92,
        "labor_rate": 26.0,
        "labor_hours": {"brunch": 1380, "dinner": 4920, "all_day": 1080},
        "concept_notes": (
            "Flagship model location. Two patios, brunch seven days, heavy night mix, "
            "roughly 50% food / 30% alcohol, material Nov-Apr peak season."
        ),
        "daypart_hours": {"brunch": "10:00-15:00", "dinner": "15:00-23:00", "all_day": "10:00-00:00"},
    },
    {
        "code": "ATX",
        "name": "Harbor District",
        "address": "200 Sample Ave, Harbor City, ST 00002",
        "sqft": 6100,
        "target_period_fnb_revenue": 462500,
        "post_season_factor": 0.95,
        "labor_rate": 28.0,
        "labor_hours": {"brunch": 620, "dinner": 3180, "all_day": 720},
        "concept_notes": (
            "Basement bar and private rooms, weekend daytime only, growing private event "
            "stream, footprint unlike the flagship model."
        ),
        "daypart_hours": {"brunch": "11:00-15:00 weekends", "dinner": "15:00-23:00", "all_day": "11:00-00:00"},
    },
    {
        "code": "BLD",
        "name": "University",
        "address": "300 Sample Blvd, Campus Town, ST 00003",
        "sqft": 2300,
        "target_period_fnb_revenue": 112500,
        "post_season_factor": 0.98,
        "labor_rate": 24.0,
        "labor_hours": {"brunch": 260, "dinner": 980, "all_day": 260},
        "concept_notes": (
            "Smallest footprint, below the 5,000 sq ft model minimum. Currently "
            "underperforming with a high need for menu optimization."
        ),
        "daypart_hours": {"brunch": "11:00-15:00", "dinner": "15:00-23:00", "all_day": "11:00-00:00"},
    },
]

# Brand-wide master catalog (location_id=None). Price and recipe are shared
# across the chain; only PMIX volume and labor allocation vary by location.
# "Loaded Nachos" is deliberately labor-heavy at a low food cost -- the
# food-cost mirage the Prime Cost view exists to catch.
ITEM_CATALOG = [
    # plu, name, category, daypart, prep_complexity, price, food_cost, packaging, base_units
    ("1001", "Smash Burger", "Mains", "dinner", "moderate", 18.00, 7.50, 0.40, 2100),
    ("1002", "Chicken Tender Basket", "Mains", "dinner", "moderate", 14.00, 4.20, 0.35, 2700),
    ("1003", "Veggie Power Bowl", "Mains", "dinner", "simple", 13.00, 3.90, 0.30, 900),
    ("1004", "Pulled Pork Sandwich", "Mains", "dinner", "moderate", 15.00, 5.25, 0.35, 1500),
    ("1005", "Margherita Flatbread", "Mains", "dinner", "simple", 12.00, 3.00, 0.25, 1200),
    ("1006", "Brunch Hash", "Mains", "brunch", "moderate", 16.00, 4.80, 0.35, 1350),
    ("1007", "Buttermilk Pancakes", "Mains", "brunch", "simple", 13.00, 2.60, 0.25, 1500),
    ("2001", "Loaded Nachos", "Appetizers", "dinner", "complex", 13.00, 3.00, 0.30, 1200),
    ("2002", "Pretzel Bites", "Appetizers", "dinner", "simple", 8.00, 1.80, 0.20, 2400),
    ("2003", "Mozzarella Sticks", "Appetizers", "dinner", "simple", 9.00, 2.25, 0.20, 1800),
    ("2004", "Truffle Parmesan Fries", "Appetizers", "dinner", "moderate", 11.00, 2.75, 0.25, 1500),
    ("2005", "Wings (12pc)", "Appetizers", "dinner", "moderate", 14.00, 4.90, 0.30, 1800),
    ("4001", "Molten Chocolate Cake", "Desserts", "dinner", "simple", 9.00, 2.25, 0.20, 1050),
    ("4002", "Churro Bites", "Desserts", "dinner", "simple", 7.00, 1.40, 0.15, 900),
    ("3001", "Craft Beer Draft", "Drinks", "all_day", "simple", 7.00, 1.20, 0.10, 9000),
    ("3002", "House Margarita", "Drinks", "all_day", "simple", 11.00, 2.50, 0.15, 5400),
    ("3003", "Fountain Soda", "Drinks", "all_day", "simple", 3.50, 0.30, 0.05, 7500),
    ("3004", "Cold Brew Coffee", "Drinks", "all_day", "simple", 4.50, 0.80, 0.10, 3600),
    ("3005", "Signature Cocktail", "Drinks", "all_day", "moderate", 12.00, 3.00, 0.20, 2700),
    ("9001", "Game Table Cover Fee", "Fees", "all_day", "simple", 6.00, 0.00, 0.00, 4500),
]

# Non-F&B revenue: visible in PMIX, excluded from every prime-cost calculation.
EXCLUDED_PLUS = {"9001"}

COMPETITORS_BY_LOCATION = {
    "PDX": [
        ("The Dice Tower Tavern", "110 Sample St, Riverside, ST 00001", "Loaded Nachos", 12.50),
        ("Meeple's Pub", "145 Sample St, Riverside, ST 00001", "Craft Beer Draft", 7.50),
        ("Board & Barrel", "180 Sample St, Riverside, ST 00001", "Smash Burger", 19.50),
    ],
    "ATX": [
        ("Rook's Rest Cafe", "210 Sample Ave, Harbor City, ST 00002", "Loaded Nachos", 13.50),
        ("Tabletop Taproom", "265 Sample Ave, Harbor City, ST 00002", "Craft Beer Draft", 8.00),
        ("The Gambit Grill", "290 Sample Ave, Harbor City, ST 00002", "Smash Burger", 20.00),
    ],
    "BLD": [
        ("Campus Cardhouse", "310 Sample Blvd, Campus Town, ST 00003", "Loaded Nachos", 11.00),
        ("Study Hall Brews", "355 Sample Blvd, Campus Town, ST 00003", "Cold Brew Coffee", 4.25),
        ("Quad Kitchen", "390 Sample Blvd, Campus Town, ST 00003", "Smash Burger", 16.50),
    ],
}

# Sample engagement plan. Structure is the template every engagement uses; the
# content here is illustrative, not a real client's proposal.
ENGAGEMENT_PLAN = {
    "proposal_month": "January 2026",
    "engagement_start": "2026-01-12",
    "scope": {
        "locations": ["Riverside - Flagship", "Harbor District", "University"],
        "excluded_scope": ["Locations outside the US operating entity"],
        "annual_fnb_revenue_estimate": 5000000,
        "target_roi_payback_days": 30,
        "delivery_window": "2-3 weeks from complete, validated data receipt",
        "guardrails": [
            "Surgical recommendations only; no broad price hikes.",
            "Every item-level move requires operator approve / modify / deny.",
            "Non-F&B fee PLUs are visible in PMIX but excluded from prime-cost math.",
            "Forecasted lift and validated results are clearly separated.",
        ],
    },
    "timeline": [
        {
            "phase": "I",
            "name": "Baseline & Validation Design",
            "timing": "Days 0-2 after agreement execution",
            "needs": [
                "Confirm location scope and any excluded entities.",
                "Confirm 90-day baseline period and post-implementation validation period.",
                "Confirm seasonality assumptions per market.",
            ],
            "deliverables": [
                "Signed baseline and validation period design.",
                "Treatment/control measurement plan.",
                "Seasonality rule set for the validation engine.",
            ],
        },
        {
            "phase": "II",
            "name": "Data Ingestion & Calibration",
            "timing": "Days 2-7 after complete data package",
            "needs": [
                "90-day POS PMIX export per location.",
                "Recipe cost by PLU / menu item.",
                "Location financials with gross sales, food cost, and labor cost.",
                "Labor matrix by location and daypart.",
                "Non-F&B fee PLU confirmation.",
            ],
            "deliverables": [
                "PMIX import and reconciliation gate.",
                "PLU exclusion map for non-F&B revenue.",
                "Labor allocation calibration by location.",
                "Data quality exceptions, if any, in plain English.",
            ],
        },
        {
            "phase": "III",
            "name": "Analysis",
            "timing": "Days 7-12",
            "needs": [
                "Comparable F&B competitor list with addresses near each location.",
                "Operator review of any category or daypart mapping exceptions.",
            ],
            "deliverables": [
                "Prime-cost item table by location.",
                "Star / Plowhorse / Puzzle / Dog classification.",
                "Revenue and margin Pareto views.",
                "F&B competitor pricing benchmark.",
                "Location strategic snapshots.",
            ],
        },
        {
            "phase": "IV",
            "name": "Recommendations & Client Approval",
            "timing": "Days 12-15 plus on-site review scheduling",
            "needs": [
                "Designated F&B / operations SME for review.",
                "Client approval decisions in portal: approve, modify, or deny.",
                "HQ review availability for final action-set walkthrough.",
            ],
            "deliverables": [
                "Item-level pricing and menu-architecture recommendations.",
                "Live running pro forma ticker.",
                "Approved implementation checklist.",
                "Analysis Deck and Recommendations Deck.",
            ],
        },
        {
            "phase": "V",
            "name": "Validation",
            "timing": "60-90 days after updated menu launch",
            "needs": [
                "Post-implementation PMIX exports.",
                "Updated food cost inflation assumptions.",
                "Documentation of seasonality or operating changes during the test window.",
            ],
            "deliverables": [
                "P&L bridge: projected vs. actual.",
                "Treatment/control results.",
                "Validated BPS lift.",
                "DDD Offset % metric.",
                "Validation Deck.",
            ],
        },
    ],
    "data_requirements": [
        "90-day POS PMIX export per location",
        "Location financial statements: gross sales, food cost, labor cost",
        "F&B competitor list with addresses near each location",
        "Recipe cost data by PLU / menu item",
        "Labor matrix: hours and rates by location and daypart",
        "Designated F&B / operations SME for kickoff and review sessions",
    ],
    "deliverables": [
        {"name": "Analysis Deck", "category": "Analysis & Recommendations", "status": "Included"},
        {"name": "Recommendations Deck", "category": "Analysis & Recommendations", "status": "Included"},
        {"name": "Brand Strategic Plan", "category": "Analysis & Recommendations", "status": "Included"},
        {"name": "Location Strategic Plans", "category": "Analysis & Recommendations", "status": "Included"},
        {"name": "Seasonality Matrix", "category": "Analysis & Recommendations", "status": "Included"},
        {"name": "Validation Deck", "category": "Validation", "status": "Post-launch"},
        {"name": "DDD Offset % Metric", "category": "Validation", "status": "Post-launch"},
        {"name": "Brand & Location Pro Formas", "category": "Data & Portal", "status": "Included"},
        {"name": "XLSX Data Exports", "category": "Data & Portal", "status": "Included"},
        {"name": "Client Portal Access", "category": "Data & Portal", "status": "12 months"},
    ],
    "terms": {
        "project_fee": "TBD",
        "payment_structure": "50% at execution / 50% at final delivery",
        "invoice_1": "TBD",
        "invoice_2": "TBD",
        "delivery_window": "2-3 weeks from complete data receipt",
        "onsite_review": "One HQ recommendation-review trip; economy travel billed at cost with prior approval.",
        "optional_monitoring": [
            "Essential: monthly PMIX snapshot, margin trend dashboard, competitor price tracking.",
            "Professional: Essential plus tune-up recommendations, BOH labor efficiency dashboard, feedback refresh.",
            "Executive: Professional plus quarterly strategic review deck and new-item profit modeling.",
        ],
    },
    "calendar": {
        "assumes": "Sample schedule anchored to an agreement executed Monday, January 12, 2026",
        "data_checklist": [
            {"item": "Designated F&B/operations SME for kickoff + review sessions", "due": "2026-01-14", "status": "outstanding"},
            {"item": "F&B competitor set confirmation per location", "due": "2026-01-14", "status": "outstanding"},
            {"item": "Signed Baseline & Validation Period Design document", "due": "2026-01-16", "status": "outstanding"},
            {"item": "90-day POS PMIX export - each location", "due": "2026-01-16", "status": "outstanding"},
            {"item": "Location financial statements (gross sales, food cost, labor cost)", "due": "2026-01-16", "status": "outstanding"},
            {"item": "Recipe cost data by PLU / menu item (menu master)", "due": "2026-01-16", "status": "outstanding"},
            {"item": "Labor matrix (hours + rates by location and daypart)", "due": "2026-01-16", "status": "outstanding"},
            {"item": "Non-F&B fee PLU identification for exclusion", "due": "2026-01-16", "status": "outstanding"},
            {"item": "Seasonality parameters confirmation (weekly revenue bands)", "due": "2026-01-16", "status": "outstanding"},
        ],
        "milestones": [
            {"date": "2026-01-12", "name": "Agreements executed - engagement start", "owner": "both", "type": "milestone"},
            {"date": "2026-01-12", "name": "Invoice 1 issued (50% of project fee)", "owner": "ddd", "type": "payment"},
            {"date": "2026-01-13", "name": "Kickoff call: data package walkthrough, baseline period, seasonality, competitor sets", "owner": "both", "type": "milestone"},
            {"date": "2026-01-14", "name": "Baseline & Validation Period Design document (for client signature)", "owner": "ddd", "type": "deliverable"},
            {"date": "2026-01-16", "name": "Complete client data package received - engagement clock starts", "owner": "client", "type": "milestone"},
            {"date": "2026-01-21", "name": "Data-quality & reconciliation flags reported (Phase II gate)", "owner": "ddd", "type": "deliverable"},
            {"date": "2026-01-28", "name": "Seasonality Matrix", "owner": "ddd", "type": "deliverable"},
            {"date": "2026-02-02", "name": "Analysis Deck + Recommendations Deck delivered; portal approval window opens", "owner": "ddd", "type": "deliverable"},
            {"date": "2026-02-02", "name": "Brand Strategic Plan + Location Strategic Plans", "owner": "ddd", "type": "deliverable"},
            {"date": "2026-02-05", "name": "On-site recommendation review at client HQ", "owner": "both", "type": "milestone"},
            {"date": "2026-02-09", "name": "Approved action set: implementation checklist (PDF + XLSX) + final pro formas", "owner": "ddd", "type": "deliverable"},
            {"date": "2026-02-09", "name": "Invoice 2 issued (50% of project fee)", "owner": "ddd", "type": "payment"},
            {"date": "2026-02-23", "name": "Client implements approved menu changes (target)", "owner": "client", "type": "milestone"},
            {"date": "2026-05-24", "name": "90-day post-implementation measurement window closes", "owner": "both", "type": "milestone"},
            {"date": "2026-05-28", "name": "Validation Deck: P&L bridge, treatment/control, validated BPS lift, Offset %", "owner": "ddd", "type": "deliverable"},
            {"date": "2026-05-28", "name": "Monitoring tier decision (Essential / Professional / Executive) - optional", "owner": "client", "type": "milestone"},
        ],
    },
    "franchise_angle": [
        "The flagship is the model location and should be optimized before replication.",
        "Validated basis-point lift can support internal Item 19 / FDD data work without legal-claim language.",
        "A recurring annual menu review creates a system-wide franchisee profitability loop.",
        "A tighter menu is easier to train, staff, and execute across franchised units.",
    ],
}


def _base_fnb_revenue() -> float:
    return sum(price * base_units for plu, _, _, _, _, price, _, _, base_units in ITEM_CATALOG if plu not in EXCLUDED_PLUS)


def _engagement_plan_doc(tenant_id: str) -> dict:
    return {
        "_id": new_id(),
        "tenant_id": tenant_id,
        "brand_name": TENANT_NAME,
        **ENGAGEMENT_PLAN,
        "created_at": datetime.now(timezone.utc),
    }


async def seed(db) -> dict:
    existing = await db.tenants.find_one({"slug": TENANT_SLUG})
    if existing:
        # The plan is static engagement config: refresh it in place so a live
        # deployment picks up schedule/checklist edits on the next boot. Nothing
        # operator-entered (recommendations, decisions) is touched.
        await db.engagement_plans.delete_many({"tenant_id": existing["_id"]})
        await db.engagement_plans.insert_one(_engagement_plan_doc(existing["_id"]))
        locations = await db.locations.find({"tenant_id": existing["_id"]}).to_list(length=None)
        return {
            "tenant_id": existing["_id"],
            "api_token": existing["api_token"],
            "location_ids": {loc["code"]: loc["_id"] for loc in locations},
        }

    tenant_id = new_id()
    await db.tenants.insert_one(
        {
            "_id": tenant_id,
            "name": TENANT_NAME,
            "slug": TENANT_SLUG,
            "api_token": DEMO_TENANT_TOKEN,
            "monitoring_tier": "professional",
            "is_demo": True,
            # The portal reads its analysis and validation windows from here, so
            # the periods live in exactly one place.
            "period_start": PERIOD_START,
            "period_end": PERIOD_END,
            "post_period_start": POST_PERIOD_START,
            "post_period_end": POST_PERIOD_END,
            "created_at": datetime.now(timezone.utc),
        }
    )

    await db.engagement_plans.insert_one(_engagement_plan_doc(tenant_id))

    for plu, name, category, daypart, complexity, price, food_cost, packaging, _ in ITEM_CATALOG:
        await db.menu_items.insert_one(
            {
                "_id": new_id(),
                "tenant_id": tenant_id,
                "location_id": None,
                "plu": plu,
                "name": name,
                "category": category,
                "daypart": daypart,
                "prep_complexity": complexity,
                "price": price,
                "recipe_food_cost": food_cost,
                "packaging_cost": packaging,
                "is_excluded": plu in EXCLUDED_PLUS,
            }
        )

    location_ids: dict[str, str] = {}
    base_revenue = _base_fnb_revenue()
    for loc in LOCATIONS:
        location_id = new_id()
        location_ids[loc["code"]] = location_id
        await db.locations.insert_one(
            {
                "_id": location_id,
                "tenant_id": tenant_id,
                "name": loc["name"],
                "code": loc["code"],
                "address": loc["address"],
                "sqft": loc["sqft"],
                "concept_notes": loc["concept_notes"],
                "daypart_hours": loc["daypart_hours"],
                "seasons": SEASONS,
                "annualized_fnb_revenue_estimate": loc["target_period_fnb_revenue"] * 4,
            }
        )

        scale = loc["target_period_fnb_revenue"] / base_revenue

        pmix_docs = []
        pos_total_fnb = 0.0
        for plu, name, category, daypart, complexity, price, food_cost, packaging, base_units in ITEM_CATALOG:
            units = max(round(base_units * scale), 1)
            revenue = round(units * price, 2)
            if plu not in EXCLUDED_PLUS:
                pos_total_fnb += revenue
            pmix_docs.append(
                {
                    "_id": new_id(),
                    "tenant_id": tenant_id,
                    "location_id": location_id,
                    "plu": plu,
                    "item_name": name,
                    "period_start": PERIOD_START,
                    "period_end": PERIOD_END,
                    "units_sold": units,
                    "gross_revenue": revenue,
                    "source": "pos_export",
                }
            )
        await db.pmix_records.insert_many(pmix_docs)

        post_pmix_docs = []
        post_pos_total_fnb = 0.0
        for plu, name, category, daypart, complexity, price, food_cost, packaging, base_units in ITEM_CATALOG:
            bump = IMPLEMENTED_PRICE_BUMPS.get(plu, 0.0)
            realized_price = price + bump
            units = max(round(base_units * scale * loc["post_season_factor"] * (ELASTICITY_DIP if bump else 1.0)), 1)
            revenue = round(units * realized_price, 2)
            if plu not in EXCLUDED_PLUS:
                post_pos_total_fnb += revenue
            post_pmix_docs.append(
                {
                    "_id": new_id(),
                    "tenant_id": tenant_id,
                    "location_id": location_id,
                    "plu": plu,
                    "item_name": name,
                    "period_start": POST_PERIOD_START,
                    "period_end": POST_PERIOD_END,
                    "units_sold": units,
                    "gross_revenue": revenue,
                    "source": "pos_export",
                }
            )
        await db.pmix_records.insert_many(post_pmix_docs)

        await db.labor_matrix.insert_many(
            [
                {
                    "_id": new_id(),
                    "tenant_id": tenant_id,
                    "location_id": location_id,
                    "daypart": daypart,
                    "hours": hours,
                    "blended_rate": loc["labor_rate"],
                    "complexity_weights": {"simple": 0.7, "moderate": 1.0, "complex": 1.65},
                }
                for daypart, hours in loc["labor_hours"].items()
            ]
        )

        # Reported gross sales carry a little realistic noise, but stay inside
        # the reconciliation tolerance so the analysis gate is open on boot.
        reported_gross_sales = round(pos_total_fnb * 1.003, 2)
        await db.financials.insert_one(
            {
                "_id": new_id(),
                "tenant_id": tenant_id,
                "location_id": location_id,
                "period_start": PERIOD_START,
                "period_end": PERIOD_END,
                "gross_sales": reported_gross_sales,
                "food_cost_actual": round(pos_total_fnb * 0.31, 2),
                "labor_cost_actual": round(sum(loc["labor_hours"].values()) * loc["labor_rate"], 2),
            }
        )

        recon = reconcile(
            location_id=location_id,
            period_start=PERIOD_START,
            period_end=PERIOD_END,
            pos_total=compute_pos_total(pmix_docs, exclude_plus=EXCLUDED_PLUS),
            reported_gross_sales=reported_gross_sales,
            tolerance_pct=2.0,
        )
        recon_doc = dict(recon)
        recon_doc["_id"] = new_id()
        recon_doc["tenant_id"] = tenant_id
        recon_doc["run_at"] = datetime.now(timezone.utc)
        *_, digest = await reconciliation_inputs(
            db, tenant_id=tenant_id, location_id=location_id,
            period_start=PERIOD_START, period_end=PERIOD_END,
        )
        recon_doc["input_digest"] = digest
        await db.reconciliation_runs.insert_one(recon_doc)

        post_reported = round(post_pos_total_fnb * 1.002, 2)
        await db.financials.insert_one(
            {
                "_id": new_id(),
                "tenant_id": tenant_id,
                "location_id": location_id,
                "period_start": POST_PERIOD_START,
                "period_end": POST_PERIOD_END,
                "gross_sales": post_reported,
                "food_cost_actual": round(post_pos_total_fnb * 0.325, 2),
                "labor_cost_actual": round(
                    sum(loc["labor_hours"].values()) * loc["labor_rate"] * loc["post_season_factor"], 2
                ),
            }
        )

        post_recon = reconcile(
            location_id=location_id,
            period_start=POST_PERIOD_START,
            period_end=POST_PERIOD_END,
            pos_total=compute_pos_total(post_pmix_docs, exclude_plus=EXCLUDED_PLUS),
            reported_gross_sales=post_reported,
            tolerance_pct=2.0,
        )
        post_recon_doc = dict(post_recon)
        post_recon_doc["_id"] = new_id()
        post_recon_doc["tenant_id"] = tenant_id
        post_recon_doc["run_at"] = datetime.now(timezone.utc)
        *_, digest = await reconciliation_inputs(
            db, tenant_id=tenant_id, location_id=location_id,
            period_start=POST_PERIOD_START, period_end=POST_PERIOD_END,
        )
        post_recon_doc["input_digest"] = digest
        await db.reconciliation_runs.insert_one(post_recon_doc)

        await db.competitors.insert_many(
            [
                {
                    "_id": new_id(),
                    "tenant_id": tenant_id,
                    "location_id": location_id,
                    "competitor_name": competitor_name,
                    "address": address,
                    "item_name": item_name,
                    "price": price,
                }
                for competitor_name, address, item_name, price in COMPETITORS_BY_LOCATION[loc["code"]]
            ]
        )

    # Pre-generate pending recommendations so the Approval Queue has real,
    # computed data out of the box rather than a hand-written fixture.
    for location_id in location_ids.values():
        items = await build_location_item_metrics(
            db,
            tenant_id=tenant_id,
            location_id=location_id,
            period_start=PERIOD_START,
            period_end=PERIOD_END,
        )
        if not items:
            continue

        location = await db.locations.find_one({"_id": location_id})
        quadrant_by_plu = {q.plu: q.quadrant for q in classify_quadrants(items)}
        revenue_baseline = sum(i.revenue for i in items)
        median_prime_cost_pct = statistics.median(i.prime_cost_pct for i in items)
        recs = generate_recommendations(
            items,
            quadrant_by_plu,
            location_revenue_baseline=revenue_baseline,
            location_median_prime_cost_pct=median_prime_cost_pct,
        )

        item_by_plu = {i.plu: i for i in items}
        docs = []
        for rec in recs:
            item = item_by_plu[rec["plu"]]
            doc = dict(rec)
            doc["_id"] = new_id()
            doc["tenant_id"] = tenant_id
            doc["location_id"] = location_id
            doc["location_name"] = location["name"]
            doc["status"] = "pending"
            doc["created_at"] = datetime.now(timezone.utc)
            doc["decided_by"] = None
            doc["decided_at"] = None
            doc["final_price"] = None
            doc["_prime_cost"] = item.prime_cost
            doc["_units_sold"] = item.units_sold
            doc["_elasticity"] = -0.6
            doc["_location_revenue_baseline"] = revenue_baseline
            docs.append(doc)
        if docs:
            await db.recommendations.insert_many(docs)

    return {"tenant_id": tenant_id, "api_token": DEMO_TENANT_TOKEN, "location_ids": location_ids}


async def _main():
    from app.db import get_database

    db = get_database()
    result = await seed(db)
    print(f"Seeded {TENANT_NAME} demo tenant.")
    print(f"  tenant_id:  {result['tenant_id']}")
    print(f"  api_token:  {result['api_token']}  (use as: Authorization: Bearer <token>)")
    print(f"  locations:  {result['location_ids']}")


if __name__ == "__main__":
    asyncio.run(_main())
