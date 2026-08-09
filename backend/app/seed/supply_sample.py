"""Supply Agent sample data -- fictional suppliers, fictional prices.

Two-vendor price comparison plus a standalone single-vendor reference catalog,
sized to exercise every state the Supply Agent UI can render: high / review /
weak match confidence, each side cheaper, ties, and unscored rows.

Derived figures (per-unit price, diff, diff %, cheaper supplier) are computed
here from the raw pack/price inputs rather than transcribed, so the seeded rows
can never disagree with their own arithmetic.

Real engagements replace this by importing the client's own order guides
through the upload / Drive scan path; nothing in this file is client data.

Run directly (after the demo tenant exists):
    python -m app.seed.supply_sample
"""
from __future__ import annotations

import asyncio

from app.utils import new_id

SUPPLIER_A = "Northwind Foodservice"
SUPPLIER_B = "Cascade Provisions"
CATALOG_SUPPLIER = "Harborline Supply"

# line, a_product_no, a_description, a_pack, a_price, a_unit, compare_unit, a_qty,
# b_product_no, b_description, b_brand, b_pack, b_price, b_qty, confidence, score, notes
COMPARISON_ROWS = [
    (1, "1841238", "SAUCE, CHEESE QUESO YELLOW FROZEN BOIL-IN-BAG", "4/5 LB", 78.54, "CS", "OZ", 320.0,
     "3401081", "SAUCE, CHEESE QUESO YELLOW RTU", "SAMPLE", "6/5 LB", 108.40, 480.0, "High", 0.94, None),
    (2, "1029446", "FRY, POTATO 3/8 STRAIGHT CUT SKIN-ON", "6/5 LB", 42.10, "CS", "LB", 30.0,
     "2210567", "FRY, POTATO 3/8 STRAIGHT CUT SKIN-ON", "SAMPLE", "6/5 LB", 39.85, 30.0, "High", 0.97, None),
    (3, "1104772", "CHEESE, MOZZARELLA SHREDDED LOW MOISTURE", "4/5 LB", 71.20, "CS", "LB", 20.0,
     "3310298", "CHEESE, MOZZARELLA SHREDDED PART SKIM", "SAMPLE", "4/5 LB", 74.60, 20.0, "High", 0.95, None),
    (4, "1552013", "CHICKEN, TENDER BREADED 1 OZ FROZEN", "2/5 LB", 58.90, "CS", "LB", 10.0,
     "3455120", "CHICKEN, TENDERLOIN BREADED FROZEN", "SAMPLE", "2/5 LB", 55.15, 10.0, "High", 0.93, None),
    (5, "1770914", "BEEF, PATTY 4 OZ 80/20 FROZEN", "40/4 OZ", 96.75, "CS", "LB", 10.0,
     "3612044", "BEEF, PATTY 4 OZ 80/20 FROZEN", "SAMPLE", "40/4 OZ", 96.75, 10.0, "High", 0.99, "Identical spec"),
    (6, "1330285", "OIL, FRYING CLEAR ZERO TRANS FAT", "35 LB", 44.30, "CS", "LB", 35.0,
     "3120776", "OIL, FRYING CLEAR HIGH STABILITY", "SAMPLE", "35 LB", 41.95, 35.0, "High", 0.92, None),
    (7, "1908341", "TORTILLA CHIP, YELLOW ROUND RESTAURANT", "6/2 LB", 33.60, "CS", "LB", 12.0,
     "3730118", "TORTILLA CHIP, YELLOW ROUND", "SAMPLE", "8/2 LB", 47.20, 16.0, "Review", 0.81,
     "Pack size differs -- per-pound compare"),
    (8, "1245609", "BACON, SLICED 18-22 CT LAYFLAT", "15 LB", 71.85, "CS", "LB", 15.0,
     "3288450", "BACON, SLICED 18-22 CT LAYFLAT", "SAMPLE", "15 LB", 68.40, 15.0, "High", 0.96, None),
    (9, "1661730", "PRETZEL, SOFT BITE FROZEN SALTED", "6/2.5 LB", 52.40, "CS", "LB", 15.0,
     "3540922", "PRETZEL, SOFT NUGGET FROZEN", "SAMPLE", "6/2.5 LB", 54.90, 15.0, "Review", 0.78,
     "Shape differs (bite vs nugget) -- confirm before switching"),
    (10, "1417208", "CHEESE STICK, MOZZARELLA BREADED FROZEN", "2/5 LB", 63.15, "CS", "LB", 10.0,
     "3390614", "CHEESE STICK, MOZZARELLA BREADED", "SAMPLE", "2/5 LB", 60.05, 10.0, "High", 0.94, None),
    (11, "1802255", "WING, CHICKEN JUMBO FROZEN", "2/10 LB", 118.40, "CS", "LB", 20.0,
     "3660831", "WING, CHICKEN JUMBO IQF", "SAMPLE", "2/10 LB", 121.90, 20.0, "High", 0.91, None),
    (12, "1093467", "COFFEE, WHOLE BEAN DARK ROAST", "6/2 LB", 96.20, "CS", "LB", 12.0,
     "3011884", "COFFEE, WHOLE BEAN FRENCH ROAST", "SAMPLE", "6/2 LB", 89.75, 12.0, "Review", 0.76,
     "Roast profile differs -- cupping check before switching"),
    (13, "1288103", "SYRUP, VANILLA FLAVORED PUMP BOTTLE", "4/1 L", 38.90, "CS", "L", 4.0,
     "3155470", "SYRUP, VANILLA PUMP BOTTLE", "SAMPLE", "6/1 L", 56.10, 6.0, "Review", 0.83,
     "Pack size differs -- per-liter compare"),
    (14, "1523998", "PORK, SHOULDER BUTT BONELESS", "2/8 LB AVG", 84.55, "CS", "LB", 16.0,
     "3477206", "PORK, BUTT BONELESS VACUUM PACK", "SAMPLE", "2/8 LB AVG", 79.30, 16.0, "High", 0.93, None),
    (15, "1355712", "DOUGH, PIZZA FLATBREAD 10 IN PAR-BAKED", "24 CT", 46.80, "CS", "EA", 24.0,
     "3244019", "FLATBREAD, 10 IN PAR-BAKED CRUST", "SAMPLE", "24 CT", 44.15, 24.0, "High", 0.90, None),
    (16, "1730046", "LETTUCE, ROMAINE CHOPPED WASHED", "6/2 LB", 31.25, "CS", "LB", 12.0,
     "3580337", "LETTUCE, ROMAINE CHOPPED", "SAMPLE", "6/2 LB", 31.25, 12.0, "High", 0.98, "Tie at current pricing"),
    (17, "1611884", "CHOCOLATE CAKE, MOLTEN INDIVIDUAL FROZEN", "24/3.5 OZ", 68.30, "CS", "EA", 24.0,
     "3505912", "CAKE, CHOCOLATE MOLTEN 3.5 OZ", "SAMPLE", "24/3.5 OZ", 71.55, 24.0, "High", 0.92, None),
    (18, "1466350", "CHURRO, CINNAMON SUGAR FROZEN", "12/1 LB", 49.40, "CS", "LB", 12.0,
     "3399471", "CHURRO BITES, CINNAMON SUGAR", "SAMPLE", "10/1 LB", 43.90, 10.0, "Weak", 0.58,
     "Cut and count differ -- not comparable without a spec sheet"),
    (19, "1922177", "TRUFFLE OIL, BLACK FLAVORED", "6/750 ML", 88.65, "CS", "ML", 4500.0,
     "3705628", "OIL, TRUFFLE BLACK INFUSED", "SAMPLE", "12/250 ML", 92.10, 3000.0, "Weak", 0.52,
     "Concentration not stated on either guide"),
    (20, "1180559", "SODA, FOUNTAIN SYRUP COLA BAG-IN-BOX", "5 GAL", 108.90, "EA", "GAL", 5.0,
     "3060293", "SYRUP, COLA FOUNTAIN BAG-IN-BOX", "SAMPLE", "5 GAL", 104.25, 5.0, "High", 0.95, None),
]

# category, product, code, packaging, price
CATALOG_ROWS = [
    ("Cleaning Supplies", "Espresso Machine Cleaner Powder 20 OZ", "10148400", "EA/20OZ", 6.80),
    ("Cleaning Supplies", "Foaming Hand Soap", "10037600", "GAL", 15.01),
    ("Cleaning Supplies", "Sanitizer Tablets, 100 CT", "10041220", "EA/100CT", 22.40),
    ("Cleaning Supplies", "Degreaser Concentrate", "10052110", "GAL", 18.75),
    ("Disposables", "Hot Cup 12 OZ, Double Wall", "10210455", "CS/1000", 89.50),
    ("Disposables", "Hot Cup Lid, Black", "10210460", "CS/1000", 41.20),
    ("Disposables", "Cold Cup 16 OZ, Clear PET", "10211030", "CS/1000", 96.35),
    ("Disposables", "Takeout Container, 3-Compartment", "10215577", "CS/200", 63.90),
    ("Disposables", "Kraft Napkin, Dispenser Fold", "10218812", "CS/6000", 54.10),
    ("Disposables", "Paper Straw, Wrapped 7.75 IN", "10219004", "CS/3000", 38.60),
    ("Coffee Bar", "Oat Beverage, Barista Edition", "10310021", "CS/12/32OZ", 47.85),
    ("Coffee Bar", "Chai Concentrate", "10310188", "CS/6/32OZ", 62.40),
    ("Coffee Bar", "Matcha Powder, Culinary Grade", "10310299", "EA/1KG", 58.20),
    ("Coffee Bar", "Espresso Filter Basket, 58 MM", "10312077", "EA", 24.95),
    ("Syrups", "Vanilla Syrup, Pump Bottle", "10405512", "EA/1L", 11.30),
    ("Syrups", "Caramel Syrup, Pump Bottle", "10405513", "EA/1L", 11.30),
    ("Syrups", "Hazelnut Syrup, Pump Bottle", "10405514", "EA/1L", 11.75),
    ("Syrups", "Syrup Pump, Universal", "10405600", "EA", 4.15),
    ("Bar Supplies", "Cocktail Shaker, 28 OZ Stainless", "10501144", "EA", 19.60),
    ("Bar Supplies", "Bar Towel, Ribbed Cotton", "10501908", "DZ", 27.30),
]


def build_comparison_rows() -> list[dict]:
    """Raw pack/price in, fully derived comparison rows out."""
    rows = []
    for (
        line, a_no, a_desc, a_pack, a_price, a_unit, compare_unit, a_qty,
        b_no, b_desc, b_brand, b_pack, b_price, b_qty, confidence, score, notes,
    ) in COMPARISON_ROWS:
        a_per_unit = round(a_price / a_qty, 4)
        b_per_unit = round(b_price / b_qty, 4)
        # "Weak" matches are not comparable spec-for-spec, so they carry no
        # diff and no cheaper-supplier call -- a human resolves them first.
        if confidence == "Weak":
            diff = diff_pct = None
            cheaper = "Need review"
        else:
            diff = round(b_per_unit - a_per_unit, 4)
            diff_pct = round(diff / a_per_unit * 100, 2) if a_per_unit else None
            cheaper = "Tie" if diff == 0 else (SUPPLIER_B if diff < 0 else SUPPLIER_A)
        rows.append(
            {
                "line": line,
                "supplier_a": SUPPLIER_A,
                "supplier_a_product_number": a_no,
                "supplier_a_description": a_desc,
                "supplier_a_pack": a_pack,
                "supplier_a_price": a_price,
                "supplier_a_price_unit": a_unit,
                "supplier_a_compare_unit": compare_unit,
                "supplier_a_qty_in_unit": a_qty,
                "supplier_a_dollar_per_unit": a_per_unit,
                "supplier_b": SUPPLIER_B,
                "supplier_b_product_number": b_no,
                "supplier_b_description": b_desc,
                "supplier_b_brand": b_brand,
                "supplier_b_pack": b_pack,
                "supplier_b_price": b_price,
                "supplier_b_price_unit": a_unit,
                "supplier_b_compare_unit": compare_unit,
                "supplier_b_qty_in_unit": b_qty,
                "supplier_b_dollar_per_unit": b_per_unit,
                "diff_dollar_per_unit": diff,
                "diff_pct": diff_pct,
                "cheaper_supplier": cheaper,
                "match_confidence": confidence,
                "match_score": score,
                "notes": notes,
            }
        )
    return rows


def build_catalog_rows() -> list[dict]:
    return [
        {
            "supplier": CATALOG_SUPPLIER,
            "category": category,
            "vendor_item": product,
            "product": product,
            "code": code,
            "packaging": packaging,
            "price_raw": f"${price:,.2f}",
            "price": price,
        }
        for category, product, code, packaging, price in CATALOG_ROWS
    ]


async def seed_supply_sample(db, tenant_id: str) -> dict:
    comparison_docs = [dict(row, _id=new_id(), tenant_id=tenant_id) for row in build_comparison_rows()]
    await db.supplier_price_comparisons.delete_many({"tenant_id": tenant_id})
    if comparison_docs:
        await db.supplier_price_comparisons.insert_many(comparison_docs)

    catalog_docs = [dict(row, _id=new_id(), tenant_id=tenant_id) for row in build_catalog_rows()]
    await db.supplier_catalog_items.delete_many({"tenant_id": tenant_id, "supplier": CATALOG_SUPPLIER})
    if catalog_docs:
        await db.supplier_catalog_items.insert_many(catalog_docs)

    return {"comparisons": len(comparison_docs), "catalog": len(catalog_docs)}


async def _main():
    from app.db import get_database
    from app.seed.demo import TENANT_SLUG

    db = get_database()
    tenant = await db.tenants.find_one({"slug": TENANT_SLUG})
    if not tenant:
        raise SystemExit(f"Tenant '{TENANT_SLUG}' not found -- run app.seed.demo first.")
    counts = await seed_supply_sample(db, tenant["_id"])
    print(f"Seeded {counts['comparisons']} price comparison rows and {counts['catalog']} catalog rows.")


if __name__ == "__main__":
    asyncio.run(_main())
