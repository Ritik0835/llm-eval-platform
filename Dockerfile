FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/home/eval
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 eval && useradd --gid 10001 --create-home --uid 10001 eval \
    && mkdir /app/runs && chown eval:eval /app/runs
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY evalplatform/ evalplatform/
COPY targets/ targets/
COPY tools/ tools/
COPY suite/ suite/
COPY smoke/ smoke/
COPY docs/RUBRIC*.md docs/
USER 10001:10001
CMD ["python", "-m", "evalplatform.gate"]
