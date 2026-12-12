FROM python:3.11-slim

WORKDIR /app

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
ENV GIT_PYTHON_REFRESH=quiet

COPY model-governance/requirements.txt model-governance/requirements.txt

RUN pip install --no-cache-dir -r model-governance/requirements.txt

COPY agent/__init__.py agent/__init__.py
COPY agent/llm_client.py agent/llm_client.py
COPY model-governance/ model-governance/
COPY config/model-governance/ config/model-governance/

CMD ["python", "model-governance/register_model.py"]
