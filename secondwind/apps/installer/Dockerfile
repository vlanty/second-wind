# Published by the `images` job (.github/workflows/tests.yml). To build by hand, from the repository root:
#   docker build -f secondwind/apps/installer/Dockerfile -t second-wind-installer .
#
# The questions of a server install: `deploy/vps/install.sh` runs this image as the person (--user) with the
# installation folder mounted at /work, and it writes the settings and keys (.env) and the files of this
# version (compose.yml, second-wind) there. It has no access to Docker and holds no keys of its own.
FROM python:3.12-slim
WORKDIR /app
COPY LICENSE.md ./
COPY scripts/setup.py scripts/
COPY scripts/installer/ scripts/installer/
COPY deploy/vps/compose.yml deploy/vps/second-wind deploy/vps/
COPY docs/avatar-telegram.jpg docs/
ENTRYPOINT ["python3", "scripts/setup.py"]
