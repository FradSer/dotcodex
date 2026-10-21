FROM node:24-bookworm AS node
FROM python:3.13-bookworm
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
 && apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && npm install -g pnpm@11.21.0 @openai/codex@0.163.0 \
 && pip install --no-cache-dir pytest==8.4.2 PyYAML==6.0.3
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PI_OFFLINE=1 PI_SKIP_VERSION_CHECK=1 PI_TELEMETRY=off OTEL_SDK_DISABLED=true
WORKDIR /work/pi
COPY pi/ ./
RUN pnpm install --frozen-lockfile
COPY dotcodex/ /work/dotcodex/
COPY run.py /runner/run.py
# No host dependency directories or credentials enter this image.
ENTRYPOINT ["python3", "/runner/run.py"]
