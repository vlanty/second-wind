# Install on a VPS

[← Back to README](../README.md)

> [!WARNING]
> **In development.** Installing on your own server is not available yet. Today Second Wind runs
> in Google Cloud: see [Install in Google Cloud](install-gcp.md).

## What is planned

A compact version for one rented server (VPS) or a home server, for people who prefer not to use
a big cloud:

- the bot and the data collector run as containers with Docker on the same server;
- the data is kept in a database on that server, together with the original workout files;
- the server gets an HTTPS address, which Telegram needs to deliver messages to the bot;
- answers still come from Claude through its API; no local AI model is needed.

## What it will likely need

- a small Linux server with Docker; for one person a basic plan with 1–2 GB of memory should do;
- a domain name or a subdomain pointing to the server;
- the same keys as for any install: see [Setup → What you need in any case](setup.md#what-you-need-in-any-case).

## Want to help or try it first?

Follow the progress or say that you are interested in
[GitHub issues](https://github.com/vlanty/second-wind/issues).
