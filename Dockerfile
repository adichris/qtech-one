FROM node:24-bookworm-slim AS frontend
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY static ./static
COPY frontend ./frontend
COPY templates ./templates
COPY scripts ./scripts
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=frontend /app/static ./static
RUN DJANGO_DEBUG=1 python manage.py collectstatic --noinput && useradd --create-home dqtech && mkdir -p /app/runtime/private-media && chown -R dqtech:dqtech /app/runtime
USER dqtech
EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--access-logfile", "-"]
