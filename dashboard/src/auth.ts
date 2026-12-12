import { UserManager, WebStorageStateStore } from "oidc-client-ts";

// Keycloak's issuer must match what the FastAPI agent accepts
// (KEYCLOAK_URL in docker-compose.yml), so the browser talks to 127.0.0.1.
const AUTHORITY =
  import.meta.env.VITE_KEYCLOAK_AUTHORITY ??
  "http://127.0.0.1:8080/realms/shopease";

// The Keycloak client only allows redirects back to this origin.
export const APP_ORIGIN = "http://localhost:8501";

// Authorization Code Flow with PKCE: the password is typed into Keycloak's
// own login page and never reaches this application.
export const userManager = new UserManager({
  authority: AUTHORITY,
  client_id: "dashboard",
  redirect_uri: `${APP_ORIGIN}/callback`,
  post_logout_redirect_uri: `${APP_ORIGIN}/`,
  response_type: "code",
  scope: "openid profile",
  automaticSilentRenew: true,
  // Tab-scoped: closing the tab ends the session in this app.
  userStore: new WebStorageStateStore({ store: window.sessionStorage }),
});

export async function accessToken(): Promise<string | null> {
  const user = await userManager.getUser();
  return user && !user.expired ? user.access_token : null;
}
