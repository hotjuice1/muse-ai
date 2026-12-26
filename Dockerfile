FROM node:22-bookworm-slim AS build
WORKDIR /app/ui
COPY ui/package*.json ./
RUN --mount=type=secret,id=ca,target=/run/secrets/ca \
    if [ -f /run/secrets/ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/ca; fi && npm ci --no-audit
COPY ui/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=ca,target=/run/secrets/ca \
    if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi && pip install --no-cache-dir -r requirements.txt && useradd --create-home muse && mkdir /data && chown muse /data
COPY --from=build --chown=muse:muse /app/ui/dist ./ui/dist
COPY --chown=muse:muse ui/src/catalog.json ./ui/src/catalog.json
COPY --chown=muse:muse server.py presets.py images.py runpod_client.py reference.py workflow.json face_swap_workflow.json pose.png LICENSE.character-prompt-builder ./
ENV MUSE_DB=/data/muse.sqlite
USER muse
CMD ["python", "-m", "uvicorn", "server:app", "--host", "0.0.0.0", "--port", "3030"]
