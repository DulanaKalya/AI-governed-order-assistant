import jwt

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from agent.keycloak_auth import verify_token

security = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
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

    # Lets the audit middleware attribute the request to the verified user.
    request.state.actor = claims.get("preferred_username")

    return {
        "user_id": claims["sub"],
        "username": claims.get("preferred_username"),
        "roles": claims.get("realm_access", {}).get("roles", [])
    }


def get_shopease_role(user: dict) -> str:
    """Highest-privilege ShopEase role of the user; 403 if they have none."""

    roles = user["roles"]

    if "admin" in roles:
        return "admin"

    if "support-rep" in roles:
        return "support-rep"

    raise HTTPException(
        status_code=403,
        detail="No authorized ShopEase role"
    )
