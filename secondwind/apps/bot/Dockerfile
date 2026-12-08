# Published by the `images` job (.github/workflows/tests.yml). To build by hand, from the repository root:
#   docker build --platform linux/amd64 -f secondwind/apps/bot/Dockerfile -t ${BASE}/bot:latest .
FROM python:3.15-slim
WORKDIR /app
COPY requirements/bot.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
# Run unprivileged. COPY below still writes root-owned files, so the code is read-only for the process.
RUN useradd --create-home --uid 10001 app
# Folders shared with the other services of a server install (volumes copy their owner from here).
RUN mkdir -p /data /backups /state && chown 10001:10001 /data /backups && chmod 777 /state
USER app
# Build matplotlib's font cache at build time (in the app user's home), not on the first chart
# after a cold start.
RUN python -c "import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot"
COPY LICENSE.md ./
COPY secondwind/__init__.py secondwind/
COPY secondwind/core/ secondwind/core/
COPY secondwind/contracts/ secondwind/contracts/
# Vita's stickers (made by scripts/make_stickers.py).
COPY secondwind/assets/ secondwind/assets/
# Articles: the bot reads only the front matter (title, summary); the full text is on the site.
COPY kb/ kb/
COPY secondwind/adapters/ secondwind/adapters/
COPY secondwind/apps/__init__.py secondwind/apps/log_safety.py secondwind/apps/
COPY secondwind/apps/bot/ secondwind/apps/bot/
CMD ["uvicorn", "secondwind.apps.bot.main:app", "--host", "0.0.0.0", "--port", "8080"]
