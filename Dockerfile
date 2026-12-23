FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.9.26 /uv /usr/local/bin/uv
WORKDIR /work
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
ENV PATH="/work/.venv/bin:$PATH" GRADIO_ANALYTICS_ENABLED=False
COPY app app
COPY configs configs
