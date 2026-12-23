import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { App } from "./App";
import { getTenantToken, loadTenantContext, setTenantToken } from "./lib/api";
import "./styles/index.css";

const root = ReactDOM.createRoot(document.getElementById("root")!);

function render() {
  root.render(
    <React.StrictMode>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </React.StrictMode>
  );
}

function AccessForm({ message = "" }: { message?: string }) {
  const [error, setError] = React.useState(message);
  const [busy, setBusy] = React.useState(false);
  async function enter(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const form = event.currentTarget;
    const token = String(new FormData(form).get("access") ?? "").trim();
    if (!token) return setError("Enter your access token.");
    setBusy(true);
    setTenantToken(token);
    form.reset();
    try {
      await loadTenantContext();
      render();
    } catch {
      setTenantToken("");
      setError("Could not open this workspace. Check your access token and connection.");
      setBusy(false);
    }
  }
  return (
    <main className="mx-auto max-w-md px-6 pt-20">
      <h1 className="text-fire text-4xl">Margin IQ</h1>
      <form onSubmit={enter} className="mt-6 space-y-4">
        <label className="block" htmlFor="access">Workspace access token</label>
        <input type="password" id="access" name="access" required autoComplete="off"
          className="w-full border border-outline bg-surface px-3 py-3" />
        <p className="text-on-surface-variant">Use the token from your workspace administrator.
          Refreshing or closing this page signs you out.</p>
        {error && <p role="alert" className="text-fire">{error}</p>}
        <button disabled={busy} className="bg-fire text-obsidian px-5 py-3 font-bold">
          {busy ? "Checking access…" : "Open workspace"}
        </button>
      </form>
    </main>
  );
}

if (getTenantToken()) {
  loadTenantContext().then(render).catch(() => {
    setTenantToken("");
    root.render(<AccessForm message="Demo unavailable. Enter a workspace access token." />);
  });
} else {
  root.render(<AccessForm />);
}
