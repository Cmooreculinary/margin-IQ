import { useEffect, useState } from "react";
import { api, SupplyCatalogItem, SupplyComparisonRow, SupplySummary } from "../lib/api";
import { KpiCard } from "../components/KpiCard";

const fmtUsd = (n: number) => `$${n.toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
const fmtUnitPrice = (n: number | null) => (n === null ? "-" : `$${n.toFixed(4)}`);

const TRUSTED = new Set(["High", "Review"]);

function ConfidenceBadge({ confidence }: { confidence: string }) {
  const trusted = TRUSTED.has(confidence);
  const color = confidence === "High" ? "text-star" : trusted ? "text-fire" : "text-on-surface-variant";
  return <span className={`label-caps ${color}`}>{confidence}</span>;
}

/** Supplier names come from the loaded data, so the badge colors key off which
 * side of the comparison won rather than off any particular vendor. */
function CheaperBadge({ cheaper, supplierB }: { cheaper: string; supplierB: string | null }) {
  if (cheaper === "Tie") return <span className="label-caps text-on-surface-variant">Tie</span>;
  if (cheaper === "Need review") return <span className="label-caps text-on-surface-variant">Needs review</span>;
  return <span className={`label-caps ${cheaper === supplierB ? "text-star" : "text-fire"}`}>{cheaper}</span>;
}

function groupByCategory(items: SupplyCatalogItem[]): [string, SupplyCatalogItem[]][] {
  const groups = new Map<string, SupplyCatalogItem[]>();
  for (const item of items) {
    const key = item.category ?? "Uncategorized";
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key)!.push(item);
  }
  return [...groups.entries()];
}

export function SupplyAgentPage() {
  const [rows, setRows] = useState<SupplyComparisonRow[]>([]);
  const [summary, setSummary] = useState<SupplySummary | null>(null);
  const [trustedOnly, setTrustedOnly] = useState(true);
  const [cheaperFilter, setCheaperFilter] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [catalog, setCatalog] = useState<SupplyCatalogItem[]>([]);
  const [showCatalog, setShowCatalog] = useState(false);
  const [trustedAll, setTrustedAll] = useState<SupplyComparisonRow[]>([]);

  useEffect(() => {
    api.supplySummary().then(setSummary);
    // Every single-vendor reference catalog the tenant has loaded, whichever
    // suppliers those happen to be.
    api.supplyCatalog().then(setCatalog);
    // Independent of the filterable table below -- used to compute the
    // biggest-movers callouts regardless of what the table is filtered to.
    api.supplyComparisons({ trusted_only: true }).then(setTrustedAll);
  }, []);

  const supplierA = summary?.supplier_a ?? null;
  const supplierB = summary?.supplier_b ?? null;
  const catalogSuppliers = [...new Set(catalog.map((c) => c.supplier))];

  const topMovers = [...trustedAll]
    .filter((r) => r.diff_pct !== null && r.cheaper_supplier !== "Tie")
    .sort((a, b) => Math.abs(b.diff_pct!) - Math.abs(a.diff_pct!))
    .slice(0, 4);

  useEffect(() => {
    setLoading(true);
    api
      .supplyComparisons({ trusted_only: trustedOnly, cheaper_supplier: cheaperFilter || undefined })
      .then(setRows)
      .finally(() => setLoading(false));
  }, [trustedOnly, cheaperFilter]);

  return (
    <div className="p-6 max-w-[1440px] mx-auto">
      <div className="flex flex-wrap items-end justify-between gap-4 mb-2">
        <h1 className="text-3xl uppercase">Supply Agent</h1>
      </div>
      <p className="label-caps mb-8">
        {supplierA && supplierB ? `${supplierA} vs ${supplierB} order guide` : "Two-vendor order guide comparison"} |{" "}
        {summary?.total_items ?? "-"} items compared, matched line-by-line on product number, pack, and price
      </p>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-4">
        <KpiCard label="Items Compared" value={summary ? String(summary.total_items) : "-"} />
        <KpiCard
          label="Trusted Comparisons"
          value={summary ? String(summary.trusted_comparisons) : "-"}
          delta={summary ? `${summary.needs_review} need review` : undefined}
        />
        <KpiCard
          label={supplierB ? `${supplierB} Cheaper (Trusted)` : "Alternate Supplier Cheaper"}
          value={summary && supplierB ? String(summary.by_cheaper_supplier[supplierB] ?? 0) : "-"}
        />
        <KpiCard
          label="Illustrative Switching Savings"
          value={summary ? fmtUsd(summary.illustrative_switching_savings) : "-"}
          highlight
        />
      </div>

      {summary && summary.total_items > 0 && (
        <div className="border border-outline bg-surface p-5 mb-8">
          <h2 className="label-caps text-fire mb-3">What This Proves Today</h2>
          <ul className="text-sm text-on-surface-variant space-y-1.5 mb-4">
            <li>
              <span className="text-on-surface">{summary.trusted_comparisons} of {summary.total_items} lines</span>{" "}
              ({((summary.trusted_comparisons / summary.total_items) * 100).toFixed(0)}%) clear the confidence bar
              for action today. The other {summary.needs_review} have a pack-size or unit mismatch flagged for a
              human check before switching -- nothing gets auto-switched on a guess.
            </li>
            <li>
              Of the trusted lines:{" "}
              <span className="text-on-surface">
                {supplierB ? summary.by_cheaper_supplier[supplierB] ?? 0 : 0} cheaper at {supplierB ?? "supplier B"}
              </span>
              ,{" "}
              <span className="text-on-surface">
                {supplierA ? summary.by_cheaper_supplier[supplierA] ?? 0 : 0} cheaper at {supplierA ?? "supplier A"}
              </span>
              , <span className="text-on-surface">{summary.by_cheaper_supplier["Tie"] ?? 0} tie</span>.
            </li>
            <li>
              <span className="text-on-surface">{fmtUsd(summary.illustrative_switching_savings)}</span> in switching
              savings on just the trusted lines, priced at the order guide's own quantities -- a floor, not a
              ceiling, since {summary.needs_review} lines are still unscored.
            </li>
          </ul>
          {topMovers.length > 0 && (
            <>
              <h3 className="label-caps text-on-surface-variant mb-2">Biggest Movers</h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                {topMovers.map((m) => (
                  <div key={m._id} className="border border-outline/60 p-3">
                    <p className="text-sm font-body truncate" title={m.supplier_a_description}>
                      {m.supplier_a_description}
                    </p>
                    <p className={`data-num text-lg ${m.cheaper_supplier === supplierB ? "text-star" : "text-fire"}`}>
                      {m.cheaper_supplier} {Math.abs(m.diff_pct!).toFixed(1)}% cheaper
                    </p>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-3 mb-4">
        <button
          className={`label-caps px-3 py-2 border ${
            trustedOnly ? "border-fire text-fire bg-fire/10" : "border-outline text-on-surface-variant"
          }`}
          onClick={() => setTrustedOnly((v) => !v)}
        >
          {trustedOnly ? "Showing: High / Review confidence" : "Showing: All matches (incl. weak)"}
        </button>
        <select
          className="bg-obsidian border border-outline px-3 py-2 label-caps"
          value={cheaperFilter}
          onChange={(e) => setCheaperFilter(e.target.value)}
        >
          <option value="">All suppliers</option>
          {supplierA && <option value={supplierA}>Cheaper: {supplierA}</option>}
          {supplierB && <option value={supplierB}>Cheaper: {supplierB}</option>}
          <option value="Tie">Tie</option>
        </select>
      </div>

      <div className="border border-outline bg-surface p-5 overflow-x-auto">
        <table className="w-full text-left border-collapse min-w-[960px]">
          <thead className="label-caps border-b border-outline">
            <tr>
              <th className="py-2">Item ({supplierA ?? "Supplier A"})</th>
              <th className="py-2">Matched Item ({supplierB ?? "Supplier B"})</th>
              <th className="py-2 text-right">{supplierA ?? "A"} $/unit</th>
              <th className="py-2 text-right">{supplierB ?? "B"} $/unit</th>
              <th className="py-2 text-right">Diff %</th>
              <th className="py-2">Cheaper</th>
              <th className="py-2">Confidence</th>
            </tr>
          </thead>
          <tbody className="data-num text-sm">
            {loading ? (
              <tr>
                <td className="py-4 text-on-surface-variant" colSpan={7}>
                  Loading...
                </td>
              </tr>
            ) : rows.length === 0 ? (
              <tr>
                <td className="py-4 text-on-surface-variant" colSpan={7}>
                  No comparisons match this filter.
                </td>
              </tr>
            ) : (
              rows.map((row) => (
                <tr key={row._id} className="border-b border-outline/40 align-top">
                  <td className="py-1.5 font-body">
                    <div>{row.supplier_a_description}</div>
                    <div className="label-caps text-on-surface-variant">
                      {row.supplier_a_pack} | #{row.supplier_a_product_number}
                    </div>
                  </td>
                  <td className="py-1.5 font-body">
                    <div>{row.supplier_b_description}</div>
                    <div className="label-caps text-on-surface-variant">
                      {row.supplier_b_pack} {row.supplier_b_brand ? `| ${row.supplier_b_brand}` : ""} | #
                      {row.supplier_b_product_number}
                    </div>
                  </td>
                  <td className="py-1.5 text-right">{fmtUnitPrice(row.supplier_a_dollar_per_unit)}</td>
                  <td className="py-1.5 text-right">{fmtUnitPrice(row.supplier_b_dollar_per_unit)}</td>
                  <td
                    className={`py-1.5 text-right ${
                      row.diff_pct === null ? "text-on-surface-variant" : row.diff_pct < 0 ? "text-star" : "text-dog"
                    }`}
                  >
                    {row.diff_pct === null ? "-" : `${row.diff_pct > 0 ? "+" : ""}${row.diff_pct.toFixed(1)}%`}
                  </td>
                  <td className="py-1.5">
                    <CheaperBadge cheaper={row.cheaper_supplier} supplierB={supplierB} />
                  </td>
                  <td className="py-1.5">
                    <ConfidenceBadge confidence={row.match_confidence} />
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="border border-dashed border-outline bg-surface p-5 mt-8">
        <h2 className="label-caps text-fire mb-2">Price Drift Detection -- Activates on Invoice Upload</h2>
        <p className="text-sm text-on-surface-variant mb-3">
          Order guide price is list price. Invoice price is what actually got charged -- fuel surcharges, split-case
          fees, silent substitutions, and short-dated promo pricing that reverts all happen on the invoice, invisible
          to the order guide. Because the {summary?.total_items ?? 0}-item baseline above is cross-validated against
          the order guide itself, any invoice-vs-guide gap that shows up once invoices are loaded is real drift, not
          a data-quality artifact.
        </p>
        <p className="text-sm text-on-surface-variant mb-1">Once invoices are loaded, this answers:</p>
        <ul className="text-sm text-on-surface-variant list-disc list-inside space-y-1">
          <li>Are you actually paying the order-guide price, per SKU, per delivery?</li>
          <li>Is a specific SKU creeping over time -- the slow-drift case no single invoice makes obvious?</li>
          <li>Are you getting the pack you paid for -- same sticker price, fewer units on the invoice?</li>
        </ul>
      </div>

      {catalog.length > 0 && (
        <div className="border border-outline bg-surface p-5 mt-8">
          <button className="flex items-center justify-between w-full text-left" onClick={() => setShowCatalog((v) => !v)}>
            <div>
              <h2 className="label-caps text-fire">
                {catalogSuppliers.join(", ")} -- {catalog.length} items (reference catalog)
              </h2>
              <p className="text-sm text-on-surface-variant mt-1">
                Single-vendor catalogs whose product mix (disposables, syrups, coffee-bar items) doesn't overlap with
                the food comparison above, so there's no valid item-for-item price match. Listed here for reference
                only.
              </p>
            </div>
            <span className="label-caps text-fire ml-4 whitespace-nowrap">{showCatalog ? "Hide" : "Show"}</span>
          </button>

          {showCatalog && (
            <div className="mt-5 overflow-x-auto">
              {groupByCategory(catalog).map(([category, items]) => (
                <div key={category} className="mb-6">
                  <h3 className="label-caps text-on-surface-variant mb-2">{category}</h3>
                  <table className="w-full text-left border-collapse min-w-[720px]">
                    <thead className="label-caps border-b border-outline">
                      <tr>
                        <th className="py-1.5">Product</th>
                        <th className="py-1.5">Packaging</th>
                        <th className="py-1.5">Code</th>
                        <th className="py-1.5 text-right">Price</th>
                      </tr>
                    </thead>
                    <tbody className="data-num text-sm">
                      {items.map((item) => (
                        <tr key={item._id} className="border-b border-outline/40">
                          <td className="py-1.5 font-body">{item.product}</td>
                          <td className="py-1.5">{item.packaging ?? "-"}</td>
                          <td className="py-1.5">{item.code ?? "-"}</td>
                          <td className="py-1.5 text-right">{item.price_raw ?? "-"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
