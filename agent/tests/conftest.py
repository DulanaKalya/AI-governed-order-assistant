"""Isolated test configuration.

Some agent modules read their configuration at import time. These
placeholders let the unit tests import them on a clean CI runner; nothing
here contacts a real service (every external call is mocked in the tests).
"""

import os

for name, value in {
    "KEYCLOAK_URL": "http://keycloak.test",
    "KEYCLOAK_REALM": "shopease",
    "KEYCLOAK_AUDIENCE": "shopease-api",
    "AGENT_APP_DB_PASSWORD": "unit-test-placeholder",
}.items():
    os.environ.setdefault(name, value)
