# Published by the `images` job (.github/workflows/tests.yml). To build by hand, from the repository root:
#   docker build -f secondwind/apps/backup/Dockerfile -t second-wind-backup .
# Based on the database's own image, so that pg_dump is the same version as the server.
FROM postgres:18.4
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 \
    && rm -rf /var/lib/apt/lists/* \
    && ln -s /usr/bin/python3 /usr/local/bin/python
# Run unprivileged; COPY below writes root-owned files, so the code is read-only for the process.
RUN useradd --create-home --uid 10001 app \
    && mkdir -p /backups && chown 10001:10001 /backups && chmod 700 /backups
USER app
WORKDIR /app
COPY LICENSE.md ./
COPY secondwind/__init__.py secondwind/
COPY secondwind/adapters/__init__.py secondwind/adapters/
COPY secondwind/adapters/backups.py secondwind/adapters/
COPY secondwind/apps/__init__.py secondwind/apps/
COPY secondwind/apps/backup/ secondwind/apps/backup/
ENTRYPOINT []
CMD ["python", "-m", "secondwind.apps.backup.main"]
