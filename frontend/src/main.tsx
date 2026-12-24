import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { SessionProvider } from "./store";
import "./theme.css";
import "./funnel.css";

async function boot() {
  try {
    const cfg = await fetch("/api/config").then((r) => r.json());
    if (cfg.sentry_dsn_frontend) {
      const Sentry = await import("@sentry/react");
      Sentry.init({ dsn: cfg.sentry_dsn_frontend });
    }
  } catch {
    // config unavailable pre-boot is fine; the app retries
  }
  ReactDOM.createRoot(document.getElementById("root")!).render(
    <React.StrictMode>
      <BrowserRouter>
        <SessionProvider>
          <App />
        </SessionProvider>
      </BrowserRouter>
    </React.StrictMode>
  );
}

boot();
