FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt backend/
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY run.py .
COPY --from=web /web/dist frontend/dist
RUN useradd --create-home app && chown -R app /app
USER app
ENV APP_ENV=production PYTHONUNBUFFERED=1
EXPOSE 3000
CMD ["python", "run.py"]
