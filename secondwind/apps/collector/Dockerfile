# Published by the `images` job (.github/workflows/tests.yml). To build by hand, from the repository root:
#   docker build --platform linux/amd64 -f secondwind/apps/collector/Dockerfile -t ${BASE}/collector:latest .
FROM python:3.15-slim
WORKDIR /app
COPY requirements/collector.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
# Run unprivileged; COPY below still writes root-owned files, so the code is read-only for the process.
RUN useradd --create-home --uid 10001 app
# The folder for raw files on a server install (a volume copies its owner from here).
RUN mkdir -p /data && chown 10001:10001 /data
USER app
COPY LICENSE.md ./
COPY secondwind/__init__.py secondwind/
COPY secondwind/core/ secondwind/core/
COPY secondwind/contracts/ secondwind/contracts/
COPY secondwind/adapters/ secondwind/adapters/
COPY secondwind/apps/__init__.py secondwind/apps/log_safety.py secondwind/apps/
COPY secondwind/apps/collector/ secondwind/apps/collector/
CMD ["python", "-m", "secondwind.apps.collector.main"]
