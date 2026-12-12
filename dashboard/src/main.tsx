import "@fontsource/nunito/400.css";
import "@fontsource/nunito/600.css";
import "@fontsource/nunito/700.css";
import "@fontsource/nunito/800.css";
import "@fontsource/oswald/500.css";
import "@fontsource/oswald/700.css";
import "./styles.css";

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { App } from "./App";
import { APP_ORIGIN } from "./auth";

// Keycloak only redirects back to localhost:8501; move other hostnames there.
if (window.location.origin !== APP_ORIGIN && window.location.hostname === "127.0.0.1") {
  window.location.replace(APP_ORIGIN + window.location.pathname + window.location.search);
} else {
  createRoot(document.getElementById("root")!).render(
    <StrictMode>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </StrictMode>,
  );
}
