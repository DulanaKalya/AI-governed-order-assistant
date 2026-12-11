
FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONPATH=/app

COPY data-governance/ingest_and_tag_pii.py data-governance/ingest_and_tag_pii.py
COPY agent/requirements.txt agent/requirements.txt

RUN pip install --no-cache-dir -r agent/requirements.txt

COPY agent/ agent/

USER 10001:10001

EXPOSE 8000

CMD ["uvicorn", "agent.main:app", "--host", "0.0.0.0", "--port", "8000"]
