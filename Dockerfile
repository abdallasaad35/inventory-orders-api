FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY . .
RUN uv run --no-sync python manage.py collectstatic --noinput

EXPOSE 8000
CMD ["sh", "-c", "uv run --no-sync python manage.py migrate --noinput && uv run --no-sync python manage.py seed_demo && exec uv run --no-sync gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000}"]
