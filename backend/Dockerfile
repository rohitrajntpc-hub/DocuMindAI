FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --create-home appuser && chown appuser:appuser /app
COPY requirements-auth.txt .
RUN pip install --no-cache-dir --timeout 120 -r requirements-auth.txt
RUN pip install --no-cache-dir --timeout 120 python-multipart==0.0.33 && install -d -o appuser -g appuser /app/storage
COPY requirements-extraction.txt .
RUN pip install --no-cache-dir --timeout 120 -r requirements-extraction.txt
COPY --chown=appuser:appuser . .
USER appuser
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
