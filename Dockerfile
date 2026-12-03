FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml README.md ./
COPY evalgate_core ./evalgate_core
COPY evalgate_demo ./evalgate_demo
COPY evalgate_api ./evalgate_api
COPY evalgate_cli ./evalgate_cli
RUN pip install --no-cache-dir .

COPY datasets ./datasets
COPY config ./config
COPY evals ./evals

EXPOSE 8000 8001
CMD ["evalgate", "serve"]
