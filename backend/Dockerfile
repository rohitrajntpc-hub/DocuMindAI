FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install --timeout 45 --retries 8 pip==26.3.1
RUN --mount=type=cache,target=/root/.cache/pip pip install --timeout 45 --retries 8 -r requirements.txt
RUN useradd --create-home appuser && chown appuser:appuser /app
COPY requirements-auth.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install --timeout 45 --retries 8 -r requirements-auth.txt
RUN --mount=type=cache,target=/root/.cache/pip pip install --timeout 45 --retries 8 python-multipart==0.0.33 && install -d -o appuser -g appuser /app/storage
COPY requirements-extraction.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install --timeout 45 --retries 8 -r requirements-extraction.txt
COPY --chown=appuser:appuser . .
USER appuser
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
