
import os

import jwt
from dotenv import load_dotenv
from jwt import PyJWKClient

load_dotenv()

KEYCLOAK_URL = os.environ["KEYCLOAK_URL"]
REALM = os.environ["KEYCLOAK_REALM"]
AUDIENCE = os.environ["KEYCLOAK_AUDIENCE"]

ISSUER = f"{KEYCLOAK_URL}/realms/{REALM}"

JWKS_URL = os.getenv(
    "KEYCLOAK_JWKS_URL",
    f"{ISSUER}/protocol/openid-connect/certs"
)

jwks_client = PyJWKClient(JWKS_URL)


def verify_token(token: str) -> dict:

    signing_key = jwks_client.get_signing_key_from_jwt(token)

    claims = jwt.decode(
        token,
        signing_key.key,
        algorithms=["RS256"],
        issuer=ISSUER,
        audience=AUDIENCE,
        options={
            "require": ["exp", "iss", "aud", "sub"]
        }
    )

    return claims