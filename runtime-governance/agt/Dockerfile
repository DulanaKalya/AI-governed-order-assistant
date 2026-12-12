FROM openpolicyagent/opa:1.4.2 AS opa

FROM rust:bookworm

# Pinned toolkit commit (set AGT_COMMIT in .env) for reproducible builds.
ARG AGT_COMMIT

RUN test -n "$AGT_COMMIT" || (echo "AGT_COMMIT build argument is required" && exit 1)

RUN apt-get update && apt-get install -y \
    python3 python3-venv git build-essential \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m venv /opt/venv

ENV PATH="/opt/venv/bin:$PATH"
ENV PYTHONUNBUFFERED=1

# The ACS engine evaluates Rego policies with the OPA binary.
COPY --from=opa /opa /usr/local/bin/opa

RUN git init /opt/agt \
    && git -C /opt/agt remote add origin \
    https://github.com/microsoft/agent-governance-toolkit.git \
    && git -C /opt/agt fetch --depth 1 origin "$AGT_COMMIT" \
    && git -C /opt/agt checkout FETCH_HEAD

# Built from source: the published compatibility SDK can lag the documented API.
RUN pip install --no-cache-dir \
    /opt/agt/policy-engine/sdk/python \
    fastapi==0.115.6 \
    uvicorn==0.32.1

WORKDIR /app

COPY . /app

RUN useradd --uid 10002 --no-create-home agt

USER agt

EXPOSE 8090

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8090"]
