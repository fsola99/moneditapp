# The frontend is built first and copied into the image the backend serves it from.
FROM node:22-alpine AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app

COPY backend/pyproject.toml ./backend/
COPY backend/app ./backend/app
RUN pip install --no-cache-dir ./backend

COPY --from=frontend /build/dist ./frontend/dist

# Kept outside the image so the database survives a rebuild.
ENV DATABASE_PATH=/data/moneditapp.db
VOLUME ["/data"]

EXPOSE 8000
WORKDIR /app/backend
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
