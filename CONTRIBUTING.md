# Contributing

For people who change Second Wind itself. Installing and running your own bot is covered in
[Setup](docs/setup.md) and [Operations](docs/operations.md); nothing here is needed for that.

## Running the tests

Python 3.12, from the repository root:

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements/dev.txt
.venv/bin/python -m pytest -q
```

The same tests run on GitHub for every pull request (`.github/workflows/tests.yml`).

The Postgres adapters (the VPS install) are tested on a real database. Without one those tests are
skipped locally; to run them, start a throwaway Postgres in Docker and point the tests at it:

```bash
docker run -d --name sw-pg-test -e POSTGRES_PASSWORD=test -e POSTGRES_DB=sw -p 55432:5432 postgres:18.4
SECONDWIND_TEST_DATABASE_URL=postgresql://postgres:test@localhost:55432/sw .venv/bin/python -m pytest -q
```

Each test works in its own schema and drops it afterwards.

## Documentation in two languages

The documentation has an English original in `docs/` and a Russian translation in `docs/ru/`.
When a page changes, change its translation in the same pull request: a test
(`tests/test_docs_ru.py`) checks that both have the same sections and the same commands and that
the section links work.

The same files are what GitHub shows and what the project site is built from. For notes and
warnings use GitHub alerts (`> [!NOTE]`, `> [!TIP]`, `> [!IMPORTANT]`, `> [!WARNING]`,
`> [!CAUTION]`): GitHub renders them itself, and the site turns them into its own boxes.

## Knowledge base

Articles live in `kb/<lang>/*.md` and methods in `kb/<lang>/methods/*.md`, in Russian and English.
The bot shows an article (its title, summary and a link to the site) only once a person has read
it and set its `reviewed:` date in the front matter. A test (`tests/test_methods_kb.py`) checks
that the numbers in the methods match the code in both languages.

## The project site

The articles, the methods and this documentation are published at
<https://secondwind.vlant.me>, built from this repository with Astro Starlight (`site/`). Every
installation of the bot links there; the bot itself carries only the article summaries. The site
is not for search engines (a robots meta tag and an `X-Robots-Tag` header, no sitemap).

Build locally (Node 22, see `site/.nvmrc`):

```bash
cd site && npm ci && npm run build
```

The workflow `.github/workflows/site.yml` builds the site in GitHub Actions and uploads it to
Cloudflare Pages: `main` goes to production, a pull request gets a preview link in a comment, so
changes can be read on the site before they are merged. It needs two repository secrets (GitHub →
Settings → Secrets and variables → Actions):

| Secret | Value |
|---|---|
| `CLOUDFLARE_API_TOKEN` | a Cloudflare API token with only *Account · Cloudflare Pages · Edit* |
| `CLOUDFLARE_ACCOUNT_ID` | the Cloudflare account ID |

Without them the upload is skipped. Pull requests from forks never get the secrets, so they are
only built. The custom domain is set once in the Pages project `second-wind` → Custom domains.
