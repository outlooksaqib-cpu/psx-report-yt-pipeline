FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml requirements.txt README.md LICENSE ./
COPY config ./config
COPY src ./src
RUN pip install --no-cache-dir .

ENTRYPOINT ["python", "-m", "src.pipeline"]
CMD ["--ticker", "LUCK", "--mode", "shorts"]
