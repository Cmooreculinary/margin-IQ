# Margin IQ

Menu profitability intelligence for multi-location restaurant, cafe, and
entertainment-dining operators. Margin IQ finds the basis points a menu is
hiding — item by item, location by location — using **Prime Cost** (food +
labor + packaging), not food cost alone. Nothing changes without operator
approval.

> Margin IQ — Your menu is hiding money. We surface it. You approve every move.

## What's built

This build covers **Phases 0–3** of the master roadmap end to end, plus a
seeded demo, with the data model and routes structured so Phases 4–6 extend
without rework:

| Phase | Status |
|---|---|
| 0 — Recon / schema design | done (this repo) |
| 1 — Ingestion + Prime Cost engine | done — Toast adapter, reconciliation gate, PLU exclusions, labor calibration |
| 2 — Analysis | done — quadrants, Pareto, seasonality matrix, competitor entry |
| 3 — Recommendations + approval + pro forma ticker | done |
| 4 — Portal, deliverable decks, exports | done — XLSX exports + watermarked PDF Analysis & Recommendations decks; remaining decks (Brand/Location Strategic Plans, Seasonality Matrix, Validation Deck) not yet built |
| 5 — Validation engine, P&L bridge, offset % | done — immutable signed baseline lock, post-period measurement adjusted for documented seasonality + food inflation, exactly-reconciling P&L bridge, item-level bridge, Offset % metric |
| 6 — Franchise mode, monitoring tiers | not started — `monitoring_tier` already modeled on `tenants`; franchisor/franchisee hierarchy not implemented |

## Template, not a client build

This repo is the reusable Margin IQ platform. It carries **no client data** —
no company names, addresses, order guides, supplier pricing, or engagement
documents. Everything a deployment shows comes from the tenant it is pointed
at, so the same build serves any operator:

- The portal reads its brand label and its analysis / validation periods from
  `GET /api/tenant` at startup. No company name or date range is compiled into
  the frontend bundle.
- Supply Agent renders whichever two suppliers a tenant loaded — supplier names
  come from the data (`supplier_a` / `supplier_b`), never from page copy.
- The engagement plan, menu, locations, competitors, and financials are all
  per-tenant records.

**Standing it up for a company:** deploy with `SEED_DEMO=false`, create the
tenant, and load its data through the Upload or Drive Import pages. Distribute each workspace token privately.
Enter it on the portal access screen over HTTPS. Refreshing signs out, including
on return from a full-page Drive authorization redirect. Retire any old tokens
used in frontend builds or logs before switching to a real engagement.

The Cloudflare workflow is intentionally blocked. The current container serves
both the portal and its authenticated API under one origin. A static-only upload
would omit the API. Never deploy the repository directory as static assets.
Use the combined container with a persistent database until an approved route
for both services has been tested. Older reconciliations must run again once.

**Demo dataset:** *Rook & Roast* (`backend/app/seed/demo.py`) — a wholly
fictional three-location board-game cafe brand used for demos and tests. Three
markets, ~$5M combined annualized F&B revenue, Nov-Apr peak seasonality, a
non-F&B Game Table Cover Fee PLU excluded from prime-cost math, and deliberate
labor-heavy food-cost mirage items so the Prime Cost story demos itself the
moment you look at the item table. It also seeds a Jul-Sep 2026
post-implementation period with selected price moves realized, so Validation
demos end to end: lock the Jan-Mar baseline, measure the post period, and watch
the P&L bridge and Offset % populate. Supply Agent gets 20 sample comparison
lines across two fictional suppliers plus a fictional reference catalog
(`backend/app/seed/supply_sample.py`). Every number in both files is invented.

## Architecture

```
backend/   FastAPI + SQLite — ingestion, prime cost engine, analysis,
           recommendations/approval workflow, XLSX exports
frontend/  React + TypeScript + Vite + Tailwind (Trench Design tokens)
```

**Multi-tenancy**: every collection is scoped by `tenant_id`; every route
resolves a bearer token to exactly one tenant (`app/auth.py`) and every query
downstream filters on it. There is no cross-tenant read path.

**Data-quality gate**: `POST /ingestion/reconcile` must pass before any
analysis endpoint (`/items`, `/recommendations/generate`, `/dashboard/*`) will
serve data for a location — see `app/services/gate.py`. PMIX revenue must tie
out to reported financials within a configurable tolerance (default 2%).

**Document scanning** (`app/services/document_scan.py`, portal page `/documents`):
upload a photo, screenshot, or PDF of a P&L, menu, PMIX report, labor
schedule, or competitor menu and Claude extracts the structured data
(`POST /api/ingestion/scan`). Nothing is written until the operator reviews
the extracted records in the portal and commits them
(`POST /api/ingestion/scan/commit`) — scanned data is validated against the
same schemas as hand-entered data and lands in the same collections.
Requires the `ANTHROPIC_API_KEY` environment variable (an Anthropic API key
with available credits); without it the scan endpoint returns 503 and the
rest of the app works normally.

**Google Drive integration** (`app/services/google_drive.py`, portal page
`/drive-import`): connect your Google Drive via OAuth2, browse shared folders,
and import distributor files — invoices, order
guides, price comparisons — directly into the document scanning pipeline.
Files are downloaded from Drive, fed through Claude extraction, and presented
for operator review before commit. Supports batch import of multiple files,
folder navigation with breadcrumbs, and file search. Google Sheets are
automatically exported as XLSX; PDF and image files are scanned directly;
raw spreadsheets (.xlsx, .xls, .xlsm) prompt the operator to export as PDF
first since AI vision works on rendered documents, not raw cell data.
Requires `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` environment variables
(Google OAuth2 credentials); without them the Drive endpoints return 503 and
the rest of the app works normally.

**Adapter-based ingestion**: `app/adapters/base.py` defines the POS adapter
interface; `app/adapters/toast.py` is the v1 implementation. Square, Clover,
and Lightspeed adapters drop in without touching the ingestion pipeline,
reconciliation, or prime cost engine.

**Prime Cost engine** (`app/services/prime_cost.py`): computes food + labor +
packaging cost per item, contribution margin in $ and %, and flags the
"food-cost mirage" — items with a strong food-cost margin but a poor
prime-cost margin once labor is allocated in.

**Labor allocation** (`app/services/labor_allocation.py`): spreads a
location's actual labor cost across items by prep-complexity tier
(simple/moderate/complex, weights 0.7/1.0/1.6 by default) × daypart volume.
Fully operator-editable via `labor_matrix.complexity_weights`.

**Menu engineering** (`app/services/menu_engineering.py`): Star/Plowhorse/
Puzzle/Dog quadrant classification on median popularity × median CM$, Pareto
views for revenue and margin (deliberately separate lists — they diverge),
season assignment/indexing, and competitor price-position benchmarking.

**Recommendations + pro forma** (`app/services/recommendations.py`,
`pro_forma.py`): heuristic, transparent recommendation engine — plowhorses get
a capped surgical price increase (max +12%, never a broad hike), puzzles get
reposition/bundle recs, dogs get kill recs, food-cost-mirage items get a
reengineer rec regardless of quadrant. Every price rec carries a rationale,
projected BPS lift, and a PMIX offset from an editable elasticity assumption
per quadrant. The pro forma ticker sums cash impact for `approved`/`modified`
recommendations only, at brand and location level.

## Deploying on Render

The repo ships a `render.yaml` blueprint that deploys Margin IQ as a **single
web service**: the production `Dockerfile` builds the React portal and serves
it from the FastAPI process (same origin — no CORS, one free instance).

1. **Database** — none to provision: the app uses SQLite stored on a Render
   persistent disk mounted at `/data` (configured in `render.yaml` via
   `SQLITE_PATH=/data/margin_iq.db`). Persistent disks require a paid instance
   type; on the free plan the database is wiped on every deploy/restart, which
   is fine for a throwaway demo (`SEED_DEMO=true` reseeds it) but not for a
   real engagement.
2. **Deploy** — in the Render dashboard: **New → Blueprint**, connect this
   GitHub repo, pick the `claude/margin-iq-platform-7oov21` branch (or `main`
   once merged). Render reads `render.yaml`; no database credentials are
   needed.
3. **Demo data** — the blueprint leaves demo access off. For a separate sandbox,
   provision a new database, enable SEED_DEMO and set a private DEMO_TENANT_TOKEN
   before first boot. Enter that token on the access screen. Changing the setting
   does not rotate a token already saved in the database.
4. Health check is `/health`; the portal is at `/`, interactive API docs at
   `/docs`.

Free-tier note: Render free web services sleep after inactivity and have no
persistent disk — fine for a demo; upgrade plans for production.

## Running locally

### Docker (recommended)
```bash
docker compose up
```
- API: http://localhost:8000/docs
- Frontend: http://localhost:5173

### Manual
```bash
# Backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # SQLITE_PATH defaults to ./margin_iq.db (created on first run)
uvicorn app.main:app --reload

# Seed the fictional demo tenant (optional)
python -m app.seed.demo
python -m app.seed.supply_sample   # Supply Agent sample data
# Use the configured demo credential. Seed jobs do not print tokens.

# Frontend
cd frontend
npm install
npm run dev
```

### Google Drive integration (optional)

To enable importing files from Google Drive:

1. Create a project in the [Google Cloud Console](https://console.cloud.google.com/).
2. Enable the **Google Drive API**.
3. Create an **OAuth 2.0 Client ID** (Web application type).
4. Add `http://localhost:8000/api/drive/callback` as an authorized redirect URI.
5. Set the environment variables in your `.env`:
   ```
   GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=your-client-secret
   GOOGLE_REDIRECT_URI=http://localhost:8000/api/drive/callback
   ```
6. In the portal, navigate to **Drive** in the top nav and click **Connect Google Drive**.

For production (Render), update `GOOGLE_REDIRECT_URI` to your deployed URL
(e.g. `https://margin-iq.onrender.com/api/drive/callback`) and add it as an
authorized redirect URI in the Google Cloud Console.

Only the local Vite development server attempts automatic demo access.
Production builds require a runtime token and always use the same-origin API.

### Tests
```bash
cd backend
source .venv/bin/activate
python -m pytest -q
```
Unit tests cover the prime cost engine, labor allocation, reconciliation,
menu engineering, recommendations, and the pro forma ticker as pure functions
(no DB required). `tests/test_demo_seed.py` and `tests/test_api_smoke.py`
run the seed and the full FastAPI app against an in-memory SQLite database to verify the whole stack together — auth, gate,
analysis, approval, and XLSX export.

## API surface

| Route | Purpose |
|---|---|
| `POST /ingestion/pmix` | Upload a Toast PMIX export (CSV/XLSX) for a location/period |
| `POST /ingestion/financials` | Upload reported gross sales / food / labor cost for a period |
| `POST /ingestion/labor-matrix` | Set labor hours + blended rate + complexity weights per daypart |
| `POST /ingestion/menu-items/{plu}/exclude` | Tag a non-F&B PLU (cover fee, retail) as excluded |
| `POST /ingestion/reconcile` | Run the reconciliation gate for a location/period |
| `POST /ingestion/scan` | Upload an image/PDF; Claude extracts structured records for review |
| `POST /ingestion/scan/commit` | Commit operator-reviewed scanned records to the database |
| `GET /items` | Item analysis table (prime cost, CM$/%, quadrant, mirage flag) — gated |
| `GET /items/pareto` | Revenue vs. margin Pareto (separate 80% lists) — gated |
| `GET /items/export.xlsx` | Watermarked XLSX export of the item table |
| `POST /recommendations/generate` | Generate the pending recommendation queue for a location |
| `POST /recommendations/{id}/decide` | Approve / modify / deny a recommendation |
| `GET /recommendations/pro-forma` | Running cumulative cash-flow ticker |
| `GET /dashboard/brand` / `GET /dashboard/location/{id}` | KPI roll-ups |
| `GET /tenant` | Tenant brand label + analysis / validation periods for the portal |
| `GET /supply/comparisons` / `GET /supply/summary` / `GET /supply/catalog` | Two-supplier price comparison and single-vendor reference catalogs |
| `POST /validation/baseline/lock` | Lock the immutable, digitally-acknowledged 90-day baseline |
| `POST /validation/measure` | Post-implementation measurement: P&L bridge, validated BPS lift, Offset % |
| `GET /exports/analysis-deck.pdf` / `GET /exports/recommendations-deck.pdf` | Watermarked PDF deliverable decks |
| `GET /drive/connect` | Start Google Drive OAuth2 flow — returns the consent URL |
| `GET /drive/callback` | OAuth2 callback (Google redirects here after consent) |
| `GET /drive/status` | Check if Google Drive is connected for the tenant |
| `DELETE /drive/disconnect` | Remove stored Drive credentials |
| `GET /drive/files` | Browse Drive files/folders (optional `folder_id` param) |
| `GET /drive/search` | Search Drive files by name |
| `POST /drive/import` | Download a single Drive file and extract data via Claude |
| `POST /drive/import/batch` | Download and extract multiple Drive files |

All API routes are served under the `/api` prefix (e.g. `/api/items`) so they
never collide with portal client routes. Full interactive docs at `/docs`
once the backend is running.

`GET /api/tenant` returns the tenant's brand label and its analysis /
validation periods; the portal loads it before first paint, which is what keeps
the built bundle company-agnostic.

The engagement plan (phases, dated data-needed checklist, deliverable schedule)
is stored per tenant, served at `/api/engagement/plan`, and rendered at
`/engagement` in the portal.

## Guardrails honored

- Approval-driven: the system never changes a price, only recommends. Every
  decision writes an `approval_log` entry (who, when, original rec vs. final).
- Never analyzes unreconciled data silently (`require_reconciled` gate).
- No broad price hikes — recommendations cap at +12% and round to the nearest
  quarter, with a floor check so a rounding pass never collapses an increase
  back to the sticker price.
- Tenant isolation is absolute; exports are watermarked with tenant + export
  timestamp.
- No customer PII is modeled or stored — PMIX and cost data only.
- No client data lives in this repo: the only dataset committed here is the
  fictional demo tenant, and real engagement data enters through ingestion.
