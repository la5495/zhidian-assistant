# ---------- 阶段 1：构建前端 ----------
FROM node:22-slim AS frontend

WORKDIR /front
COPY front/package*.json ./
RUN npm ci
COPY front/ ./
RUN npm run build

# ---------- 阶段 2：后端运行时 ----------
FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DATABASE_URL=sqlite:////mnt/workspace/app.db \
    UPLOAD_DIR=/mnt/workspace/uploads

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend/ /app/backend/
COPY --from=frontend /front/dist /app/backend/static/

RUN mkdir -p /mnt/workspace/uploads

WORKDIR /app/backend
EXPOSE 7860

# 魔搭创空间要求：监听 0.0.0.0:7860
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]
