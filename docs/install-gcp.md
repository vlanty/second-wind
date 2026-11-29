# Install in Google Cloud

[← Back to README](../README.md)

A step-by-step guide for a person who has never set up a cloud server. It takes about an hour, most
of it waiting. You copy commands into a terminal in the browser and answer a few questions; nothing
has to be installed on your computer.

> [!TIP]
> Read a step to the end before running its commands. If something fails, the error is usually
> explained in [Operations → Troubleshooting](operations.md#troubleshooting).

- [Before you start](#before-you-start)
- [1. Create a Google Cloud project](#1-create-a-google-cloud-project)
- [2. Open Cloud Shell and get the code](#2-open-cloud-shell-and-get-the-code)
- [3. Create the Telegram bot](#3-create-the-telegram-bot)
- [4. Get the Claude and Garmin keys](#4-get-the-claude-and-garmin-keys)
- [5. Choose the settings](#5-choose-the-settings)
- [6. Create the base and store the keys](#6-create-the-base-and-store-the-keys)
- [7. Build and start the bot](#7-build-and-start-the-bot)
- [8. Connect Telegram and check](#8-connect-telegram-and-check)
- [Installing from your own computer](#installing-from-your-own-computer)

## Before you start

You need:

- a Google account and a payment card (Google asks for it to enable billing; a one-person install
  normally stays within the free tier);
- Telegram on your phone;
- an Anthropic account with a few dollars of credit (Claude answers cost about 1–2 cents each);
- a Garmin Connect account with your watch data.

## 1. Create a Google Cloud project

A project is a separate box in Google Cloud for everything the bot uses.

1. Open [console.cloud.google.com/projectcreate](https://console.cloud.google.com/projectcreate).
2. Enter a name, for example `second-wind`, and press **Create**.
3. Write down the **project ID** shown under the name (for example `second-wind-482913`). It is
   needed later and is not always the same as the name.
4. Open [Billing](https://console.cloud.google.com/billing), link a billing account to the project
   (create one with your card if asked).

## 2. Open Cloud Shell and get the code

Cloud Shell is a terminal in the browser with every tool already installed.

1. Open [shell.cloud.google.com](https://shell.cloud.google.com/) and wait until the prompt appears.
2. Copy and run these commands, putting your project ID in place of `YOUR_PROJECT_ID`:

```bash
git clone https://github.com/vlanty/second-wind.git && cd second-wind
gcloud config set project YOUR_PROJECT_ID
```

If Cloud Shell asks to authorise, press **Authorise**.

> [!NOTE]
> If Cloud Shell was closed and you come back later, run `cd second-wind` first.

## 3. Create the Telegram bot

1. In Telegram, open [@BotFather](https://t.me/BotFather) and send `/newbot`.
2. Choose a display name (for example "Vita") and a username ending in `bot`.
3. BotFather replies with a **token** like `123456789:AA…`. Keep this message: the token is entered
   in step 6. Never share it.
4. Open your new bot and send it any message, for example "hi". This is needed to find your chat
   id in step 6.

## 4. Get the Claude and Garmin keys

**Claude (Anthropic):**

1. Open [console.anthropic.com](https://console.anthropic.com/) and sign in.
2. In **Billing**, add credit; $5 is enough for months of normal use.
3. In **API Keys**, press **Create Key** and copy the key (`sk-ant-…`). It is shown once.

**Garmin:**

1. Open [connect.garmin.com → Personal API Token](https://connect.garmin.com/app/settings/personalApiToken).
2. Press **Create Key**, choose how long it is valid (up to a year) and copy the key. It is shown
   once.

Keep both keys at hand for step 6; do not paste them anywhere else.

## 5. Choose the settings

Run:

```bash
python3 scripts/setup.py config
```

The script asks a few questions. Press **Enter** to accept the value in brackets:

| Question | What to answer |
|---|---|
| GCP project ID | your project ID (usually already filled in) |
| Region | where the servers are; `europe-west3` (Frankfurt) is fine for Europe |
| Sources | `1` (Garmin) |
| Collector schedule | how often to fetch data; the default is every 4 hours |
| Create the Terraform state bucket? | `Y` |

It writes the settings to `terraform/terraform.tfvars`. That file stays only in your Cloud Shell
and never goes to GitHub.

## 6. Create the base and store the keys

First the base: switching on the Google services, the image storage and empty places for the keys.
Run, again with your project ID:

```bash
cd terraform
terraform init -backend-config="bucket=YOUR_PROJECT_ID-tfstate"
terraform apply -target=google_project_service.apis -target=google_artifact_registry_repository.repo -target=module.secrets
```

Terraform shows what it will create and asks **Enter a value:** type `yes` and press Enter. It
takes a few minutes.

Then the keys:

```bash
python3 ../scripts/setup.py secrets
```

The script asks for each key in turn; what you type is hidden.

| It asks for | Where to get it |
|---|---|
| `telegram_bot_token` | the token from BotFather (step 3) |
| `telegram_chat_id` | open `https://api.telegram.org/bot<TOKEN>/getUpdates` in a browser, with your token in place of `<TOKEN>`, and take the number after `"chat":{"id":` |
| `anthropic_api_key` | the Claude key (step 4) |
| `garmin_personal_api_key` | the Garmin key (step 4) |
| `telegram_webhook_secret` | nothing: the script generates it |

> [!IMPORTANT]
> The bot answers only the chat whose id you enter here. If `getUpdates` shows nothing, send your
> bot another message and refresh the page.

## 7. Build and start the bot

This builds the two programs (the bot and the data collector), uploads them to your project and
starts everything. Copy the whole block; if you chose another region in step 5, change it in the
first line:

```bash
REGION=europe-west3
BASE="${REGION}-docker.pkg.dev/$(gcloud config get-value project)/fitness-ai"
gcloud auth configure-docker ${REGION}-docker.pkg.dev
docker build --platform linux/amd64 -f ../secondwind/apps/collector/Dockerfile -t ${BASE}/collector:latest .. && docker push ${BASE}/collector:latest
docker build --platform linux/amd64 -f ../secondwind/apps/bot/Dockerfile -t ${BASE}/bot:latest .. && docker push ${BASE}/bot:latest
terraform apply
```

Building takes 5–10 minutes. At the end Terraform asks again: type `yes`.

## 8. Connect Telegram and check

Tell Telegram where the bot lives:

```bash
python3 ../scripts/setup.py webhook
```

It should print `✔ webhook set`. Then fetch your data for the first time instead of waiting for
the schedule (the commands below use `REGION` from step 7; if Cloud Shell was reopened, run its
first line again):

```bash
gcloud run jobs execute fitness-collector --region ${REGION}
```

Check in Telegram:

1. Send the bot `/start`: the menu appears.
2. After a few minutes, `/status` shows when Garmin last synced.
3. `/today` shows your last workout and night; ask "how did I sleep?".

To load history from an earlier date (once, optional):

```bash
gcloud run jobs execute fitness-collector --region ${REGION} --update-env-vars BACKFILL_FROM=2024-01-01
```

Done. Updates, key renewal and troubleshooting are in [Operations](operations.md); the bot's
optional settings are in [Setup → Bot settings](setup.md#bot-settings).

## Installing from your own computer

The same steps work from a Mac, Linux or Windows (WSL) terminal instead of Cloud Shell. Install
first:

- [Google Cloud CLI](https://cloud.google.com/sdk/docs/install)
- [Terraform ≥ 1.7](https://developer.hashicorp.com/terraform/install)
- [Docker](https://docs.docker.com/engine/install/)
- Python 3.10+

and sign in once before step 2:

```bash
gcloud auth login && gcloud auth application-default login
```

On a Mac with Apple silicon the images are still built for `linux/amd64`, as in step 7; this is
slower but needed by Cloud Run.

Secret values never go into `terraform.tfvars` or Terraform state; Terraform only manages the
secret containers.
