import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { App } from "./App";
import { loadTenantContext } from "./lib/api";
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

function renderStartupError(error: unknown) {
  root.render(
    <div style={{ padding: "3rem", fontFamily: "sans-serif", color: "#e5e5e5" }}>
      <h1 style={{ fontSize: "1.5rem", marginBottom: "0.75rem" }}>Margin IQ could not start</h1>
      <p style={{ marginBottom: "0.75rem" }}>
        The portal could not load its tenant context. Check that the API is reachable and that the
        configured tenant token is valid.
      </p>
      <pre style={{ whiteSpace: "pre-wrap", opacity: 0.7 }}>{String(error)}</pre>
    </div>
  );
}

// The brand label and the analysis / validation periods all come from the
// tenant record, so they must be in hand before the first paint.
loadTenantContext().then(render).catch(renderStartupError);
