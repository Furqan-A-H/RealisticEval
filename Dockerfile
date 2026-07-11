FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY pyproject.toml README.md ./
COPY realisticeval ./realisticeval
RUN pip install --no-cache-dir .
COPY scenarios ./scenarios
COPY experiments ./experiments

RUN useradd --create-home --uid 10001 evaluator \
    && chown -R evaluator:evaluator /app
USER evaluator

EXPOSE 8000
CMD ["uvicorn", "realisticeval.app.api.main:app", "--host", "0.0.0.0", "--port", "8000"]

