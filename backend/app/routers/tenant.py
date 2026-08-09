"""Tenant context: who the portal is looking at, and which periods it should
analyze. The frontend reads its brand label and its analysis / validation
windows from here, so nothing about a specific company is compiled into the
built portal bundle."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.auth import get_current_tenant
from app.db import get_database

router = APIRouter(prefix="/tenant", tags=["tenant"])


async def _derive_periods(db, tenant_id: str) -> tuple[list, list]:
    """Fall back to the periods that actually exist in PMIX when the tenant
    record carries none -- a tenant created through the ingestion path rather
    than the demo seed still gets sensible windows."""
    records = await db.pmix_records.find({"tenant_id": tenant_id}).to_list(length=None)
    periods = sorted({(r["period_start"], r["period_end"]) for r in records})
    if not periods:
        return [], []
    # Earliest period is the baseline; latest (when there is more than one) is
    # the post-implementation window the validation engine measures.
    return list(periods[0]), list(periods[-1]) if len(periods) > 1 else []


@router.get("")
async def get_tenant_context(tenant: dict = Depends(get_current_tenant)):
    db = get_database()

    period_start, period_end = tenant.get("period_start"), tenant.get("period_end")
    post_start, post_end = tenant.get("post_period_start"), tenant.get("post_period_end")
    if not (period_start and period_end):
        baseline, post = await _derive_periods(db, tenant["_id"])
        if baseline:
            period_start, period_end = baseline
        if post and not (post_start and post_end):
            post_start, post_end = post

    return {
        "name": tenant["name"],
        "slug": tenant["slug"],
        "monitoring_tier": tenant.get("monitoring_tier"),
        "is_demo": bool(tenant.get("is_demo")),
        "period": {"period_start": period_start, "period_end": period_end},
        "post_period": {"post_period_start": post_start, "post_period_end": post_end},
    }
