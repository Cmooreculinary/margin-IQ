import { NavLink } from "react-router-dom";
import { getTenantContext } from "../lib/api";

const links = [
  { to: "/", label: "Dashboard" },
  { to: "/items", label: "Menu Engineering" },
  { to: "/approvals", label: "Approval Queue" },
  { to: "/validation", label: "Validation" },
  { to: "/supply-agent", label: "Supply Agent" },
  { to: "/engagement", label: "Engagement Plan" },
  { to: "/documents", label: "Upload" },
  { to: "/drive-import", label: "Drive" },
];

const MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];

/** "JAN-MAR 2026" from the tenant's analysis window; empty when it has none. */
function periodLabel(start: string | null, end: string | null): string {
  if (!start || !end) return "";
  const from = new Date(start);
  const to = new Date(end);
  const year = to.getUTCFullYear();
  const span = `${MONTHS[from.getUTCMonth()]}-${MONTHS[to.getUTCMonth()]}`;
  return from.getUTCFullYear() === year ? `${span} ${year}` : `${MONTHS[from.getUTCMonth()]} ${from.getUTCFullYear()}-${MONTHS[to.getUTCMonth()]} ${year}`;
}

export function TopNav() {
  // Loaded once before the app renders (see main.tsx), so the brand chip never
  // hardcodes a client name into the bundle.
  const tenant = getTenantContext();
  const period = tenant ? periodLabel(tenant.period.period_start, tenant.period.period_end) : "";

  return (
    <header className="fixed top-0 left-0 w-full z-50 flex items-center justify-between px-3 md:px-6 h-16 bg-obsidian border-b border-outline">
      <div className="flex items-center gap-5 lg:gap-8">
        <span className="font-display text-2xl text-fire uppercase tracking-wider">Margin IQ</span>
        <nav className="hidden md:flex items-center gap-4 lg:gap-6">
          {links.map((l) => (
            <NavLink
              key={l.to}
              to={l.to}
              className={({ isActive }) =>
                `label-caps pb-1 border-b-2 transition-colors ${
                  isActive ? "text-fire border-fire" : "border-transparent hover:text-on-surface"
                }`
              }
              end={l.to === "/"}
            >
              {l.label}
            </NavLink>
          ))}
        </nav>
      </div>
      {tenant && (
        <div className="hidden sm:flex items-center gap-3 border border-outline px-3 py-1 label-caps">
          {period && (
            <>
              <span>{period}</span>
              <span className="text-fire">|</span>
            </>
          )}
          <span>{tenant.name.toUpperCase()}</span>
          {tenant.is_demo && <span className="text-on-surface-variant">(DEMO)</span>}
        </div>
      )}
      <button type="button" className="label-caps shrink-0 hover:text-fire"
        onClick={() => window.location.reload()}>Sign out</button>
    </header>
  );
}
