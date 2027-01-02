# syntax=docker/dockerfile:1
# One image: the web build is compiled in a separate stage and copied into the
# Python runtime. The runtime serves the web app at / and the API at /api/ on 8080.
#
# File permissions do not come from the build machine (LOC-142). A checkout made under a
# restrictive umask (for example 077) has owner-only files, and COPY keeps those modes, so
# the non-root runtime user could not read its own code. Every app file is therefore
# normalised to root-owned, world-readable and not writable by the runtime user
# (directories 755, files 644) before it reaches the runtime stage. Only /data is writable.
#
# Base images are pinned by digest (resolved 2027-01-01 from Docker Hub, manifest
# list digests). Re-resolve and update both lines together when upgrading.
ARG NODE_IMAGE=node:24-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202
ARG PYTHON_IMAGE=python:3.11-slim@sha256:460ebf263e489b10d56154d7e3f4380623a3dbbb28c1c71d49a0a9766864801d

FROM ${NODE_IMAGE} AS web-build
WORKDIR /src/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build && chmod -R u=rwX,go=rX dist

# Swagger UI files for /api/docs (api/swagger.py). Pinned in swagger/package-lock.json; installed
# with --ignore-scripts (see swagger/build.sh).
FROM ${NODE_IMAGE} AS swagger-build
COPY swagger/ /src/swagger/
RUN bash /src/swagger/build.sh /out && chmod -R u=rwX,go=rX /out

# The API code, with modes normalised as described at the top of this file.
FROM ${PYTHON_IMAGE} AS app-files
COPY api/ /out/api/
COPY requirements.txt /out/
RUN chmod -R u=rwX,go=rX /out

FROM ${PYTHON_IMAGE} AS runtime
ARG PAPERCLIP_REVISION=unknown
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PAPERCLIP_DATA_DIR=/data \
    PAPERCLIP_WEB_DIR=/app/web/dist \
    PAPERCLIP_PUBLIC_ORIGIN=http://localhost:8080
LABEL org.opencontainers.image.title="PaperClip" \
      org.opencontainers.image.source="https://github.com/CristianScaueru/PaperClip" \
      org.opencontainers.image.revision="${PAPERCLIP_REVISION}"

# Fixed non-root identity. The retained volume must be owned by 10001:10001.
RUN groupadd --system --gid 10001 paperclip \
 && useradd --system --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin paperclip \
 && mkdir -p /data \
 && chown 10001:10001 /data

WORKDIR /app
COPY --from=app-files /out/requirements.txt ./
# --no-compile: pip's byte-compiled .pyc files embed the source mtime, which is the build-time
# clock, so two builds of the same inputs would differ. Without it the image is reproducible
# (LOC-115). Python compiles modules on first import instead.
RUN python -m pip install --no-compile -r requirements.txt

COPY --from=app-files /out/api ./api/
COPY --from=web-build /src/web/dist ./web/dist
COPY --from=swagger-build /out ./web/dist/swagger-ui/

USER 10001:10001
EXPOSE 8080
STOPSIGNAL SIGTERM

# Readiness probe. urlopen raises on any non-2xx status (503 when not ready),
# which exits the probe with a non-zero code.
HEALTHCHECK --interval=10s --timeout=2s --start-period=30s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/ready', timeout=1.5)"]

# Storage is never initialized implicitly. First use runs `python -m api init`
# once against an empty volume (see docs/deployment.md).
# --host 0.0.0.0 is required inside the container so the published port can reach the
# process. The bare command listens on 127.0.0.1 only (api/__main__.py --host default).
CMD ["python", "-m", "api", "serve", "--host", "0.0.0.0"]
