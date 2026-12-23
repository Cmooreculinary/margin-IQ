"""Only release results for the exact period and records reconciled."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime

from fastapi import HTTPException


async def reconciliation_inputs(db, *, tenant_id, location_id, period_start, period_end):
    scope = {"tenant_id": tenant_id, "location_id": location_id}
    excluded = await db.menu_items.find({
        "tenant_id": tenant_id, "is_excluded": True,
        "$or": [{"location_id": location_id}, {"location_id": None}],
    }).to_list(length=None)
    plus = {item["plu"] for item in excluded}
    rows = await db.pmix_records.find({
        **scope, "period_start": {"$gte": period_start}, "period_end": {"$lte": period_end},
    }).to_list(length=None)
    reports = await db.financials.find({
        **scope, "period_start": period_start, "period_end": period_end,
    }).sort("imported_at", -1).to_list(length=2)
    if not reports:
        raise HTTPException(404, "No reported financials on file for this location/period")
    if len(reports) > 1 and reports[0].get("imported_at") == reports[1].get("imported_at"):
        raise HTTPException(409, "Ambiguous financial reports. Re-upload the correct financials.")
    # Include identifiers and quantities, not just revenue. Replacing or splitting
    # a row can change the mix even when the dollar total stays the same.
    snapshot = [sorted(rows, key=lambda row: row["_id"]), reports[0], sorted(plus)]
    data = json.dumps(snapshot, sort_keys=True, default=str, separators=(",", ":"))
    return rows, reports[0], plus, hashlib.sha256(data.encode()).hexdigest()


async def latest_run(db, *, tenant_id, location_id, period_start=None, period_end=None):
    scope = {"tenant_id": tenant_id, "location_id": location_id}
    if (period_start is None) != (period_end is None):
        raise HTTPException(422, "Supply both period dates together.")
    if period_start is not None:
        scope.update(period_start=period_start, period_end=period_end)
    runs = await db.reconciliation_runs.find(scope).sort("run_at", -1).to_list(length=1)
    if not runs:
        return {"status": "no_reconciliation_run", "passed": False}
    run = runs[0]
    previous = run.pop("input_digest", None)
    if run["passed"]:
        # Older checks have no snapshot. Preserve history but require a fresh run.
        current = None
        if previous:
            try:
                *_, current = await reconciliation_inputs(
                    db, tenant_id=tenant_id, location_id=location_id,
                    period_start=run["period_start"], period_end=run["period_end"],
                )
            except HTTPException as error:
                if error.status_code not in (404, 409):
                    raise
        if not previous or previous != current:
            return {
                "status": "reconciliation_stale", "passed": False,
                "location_id": location_id, "period_start": run.get("period_start"),
                "period_end": run.get("period_end"),
                "explanation": "Inputs changed or were not recorded. Reconcile this period again.",
            }
    return run


async def require_reconciled(
    db, *, tenant_id: str, location_id: str, period_start: datetime, period_end: datetime,
) -> dict:
    result = await latest_run(
        db, tenant_id=tenant_id, location_id=location_id,
        period_start=period_start, period_end=period_end,
    )
    if not result["passed"]:
        raise HTTPException(409, result.get("explanation") or "Reconcile this location and period first.")
    return result
