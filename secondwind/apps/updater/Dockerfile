# Published by the `images` job (.github/workflows/tests.yml). To build by hand, from the repository root:
#   docker build -f secondwind/apps/updater/Dockerfile -t second-wind-updater .
#
# This image runs as root on purpose: reading Docker's control socket needs the socket's group, which
# differs between servers. It is the only image with that access (see deploy/vps/compose.yml); its code
# only builds `docker compose -p second-wind`, `docker pull` and read-only `inspect` commands.
FROM python:3.12-alpine
RUN apk add --no-cache docker-cli docker-cli-compose docker-cli-buildx
WORKDIR /app
COPY LICENSE.md ./
COPY secondwind/__init__.py secondwind/
COPY secondwind/core/__init__.py secondwind/core/
COPY secondwind/core/versions.py secondwind/core/
COPY secondwind/apps/__init__.py secondwind/apps/
COPY secondwind/apps/updater/ secondwind/apps/updater/
# /updater: its own files, private. /state: the notes it leaves for the bot, which only reads them.
RUN mkdir -p /updater /state && chmod 700 /updater && chmod 755 /state
CMD ["python", "-m", "secondwind.apps.updater.main"]
