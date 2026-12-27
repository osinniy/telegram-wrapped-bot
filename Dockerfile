# Telegram Wrapped Bot — polling bot, no exposed ports.
#
# Build:  docker build -t telegram-wrapped-bot .
# Data:   docker run -d --name telegram-wrapped-bot \
#             --env-file .env \
#             -v "$PWD/data:/app/data" \
#             telegram-wrapped-bot
# Process a Telegram export first (one-off, writes /app/data/chat_stats.db):
#           docker run --rm --env-file .env -v "$PWD/data:/app/data" \
#             telegram-wrapped-bot python process_data.py data/result.json

FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /uvx /bin/

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    DB_PATH=/app/data/chat_stats.db \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

RUN uv venv /opt/venv

COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv pip install --python /opt/venv/bin/python -r requirements.txt

COPY . .

RUN groupadd -r app && useradd -r -g app -d /app app \
    && mkdir -p /app/data \
    && chown -R app:app /app

USER app

CMD ["python", "-m", "src.bot"]
