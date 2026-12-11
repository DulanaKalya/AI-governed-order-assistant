
import jwt

from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from agent.keycloak_auth import verify_token

app = FastAPI(
    title="ShopEase AI Agent",
    version="1.0.0"
)

security = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Missing access token",
            headers={"WWW-Authenticate": "Bearer"}
        )

    try:
        claims = verify_token(credentials.credentials)

    except jwt.PyJWKClientConnectionError:
        raise HTTPException(
            status_code=503,
            detail="Identity provider unavailable"
        )

    except jwt.PyJWTError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"}
        )

    return {
        "user_id": claims["sub"],
        "username": claims.get("preferred_username"),
        "roles": claims.get("realm_access", {}).get("roles", [])
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/me")
def me(user: dict = Depends(get_current_user)):
    return user
