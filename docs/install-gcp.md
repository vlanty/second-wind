# Install in Google Cloud

[← Back to README](../README.md)

A step-by-step guide for a person who has never set up a cloud server. You get your keys, run one
command in a terminal in the browser and answer its questions; nothing has to be built or installed
on your computer.

> [!TIP]
> If something stops, read the message and run the same command again: the installer looks at what
> already exists and continues from there. Common errors are explained in
> [Operations → Troubleshooting](operations.md#troubleshooting).

- [Before you start](#before-you-start)
- [1. Create the Telegram bot](#1-create-the-telegram-bot)
- [2. Get the AI model and Garmin keys](#2-get-the-ai-model-and-garmin-keys)
- [3. Open Cloud Shell and get the code](#3-open-cloud-shell-and-get-the-code)
- [4. Run the installer](#4-run-the-installer)
- [5. Check](#5-check)
- [Installing from your own computer](#installing-from-your-own-computer)

## Before you start

You need:

- a Google account with a billing account: open [Billing](https://console.cloud.google.com/billing)
  once, accept Google's terms and add a payment card (a one-person install normally stays within the
  free tier);
- Telegram on your phone;
- an Anthropic (Claude) or OpenAI account with a few dollars of API credit (an answer costs about
  1–2 cents), or nothing more for Gemini: it is paid through the same Google billing;
- a Garmin Connect account with your watch data.

The project in Google Cloud, everything inside it and the link to your billing account are made by
the installer, in your own Google account.

## 1. Create the Telegram bot

Your Vita is your own Telegram bot: you create it with @BotFather and keep its token. The
step-by-step page is [Create a Telegram bot](telegram-bot.md); the installer asks for the token in
step 4.

## 2. Get the AI model and Garmin keys

You need the key of one AI model: Claude or OpenAI. Gemini (Google) needs no key here: the bot
reaches it in your own project, and the installer checks once that it answers (see
[Get a Gemini key](gemini-key.md) for what applies). The installer can store two models; the first one
answers (see [Setup](setup.md#what-you-need-in-any-case)). A second one can be
[added later](second-model.md).

- [Get a Claude key](claude-key.md)
- [Get an OpenAI key](openai-key.md), only if you chose OpenAI
- [Get a Garmin key](garmin-key.md)

Keep the keys at hand for step 4; do not paste them anywhere else. The installer shows the same
links next to each question.

## 3. Open Cloud Shell and get the code

Cloud Shell is a terminal in the browser, already signed in to your Google account.

1. Open [shell.cloud.google.com](https://shell.cloud.google.com/) and wait until the prompt appears.
2. Copy and run:

```bash
git clone https://github.com/vlanty/second-wind.git && cd second-wind
```

If Cloud Shell asks to authorise, press **Authorise**.

## 4. Run the installer

```bash
python3 scripts/setup.py
```

It asks, and shows what it is about to do before doing it. Press **Enter** to accept the value in
brackets.

| It asks | What to answer |
|---|---|
| Where should the bot run | Enter: Google Cloud is the ready one |
| Download Terraform | `Y`: the tool that creates the resources; its checksum is verified |
| Google Cloud project | pick one, or create a new one and give it an ID such as `second-wind-anna` |
| Link a billing account | `y` |
| Region | where the servers are; `europe-west3` (Frankfurt) is fine for Europe |
| How often to fetch data | Enter: every 4 hours |
| Which AI model answers | Enter for Claude, `2` for OpenAI or `3` for Gemini |
| A second model? | Enter: not now; or add the other one if you have its key |
| Create the bucket for the deployment state | `Y` |
| Apply these changes? (twice) | `Y` after looking at the list; a new install only creates things |
| `anthropic_api_key` | the Claude key (step 2), if you chose Claude |
| `openai_api_key` | the OpenAI key (step 2), if you chose OpenAI |
| `garmin_personal_api_key` | the Garmin key (step 2) |
| `telegram_bot_token` | the token from BotFather (step 1) |
| `telegram_chat_id` | open the link it shows, press **Start** in Telegram, then confirm that the name is yours |

What you type for a key is hidden. Every key is checked at once, so a wrong one is asked again
right away, and goes straight to the secret store of your project. A model key is checked with a tiny
request, which costs a fraction of a cent.

> [!IMPORTANT]
> The bot answers only the chat you confirm here. Anyone can find a bot by its username, but yours
> gives other people no answer.

Then the installer copies the ready programs into your project, starts them, connects Telegram and
fetches your data for the first time. The whole run takes about 15 minutes, most of it waiting.

> [!NOTE]
> If Cloud Shell was closed, open it again and run `cd second-wind`, then the same command.

## 5. Check

In Telegram:

1. Send the bot `/start`: the menu appears.
2. `/status` shows when Garmin last synced.
3. `/today` shows your last workout and night; ask "how did I sleep?".

The first load takes the last 30 days. To load history from an earlier date (once, optional; put your
region if it is another one):

```bash
gcloud run jobs execute fitness-collector --region europe-west3 --update-env-vars BACKFILL_FROM=2024-01-01
```

Done. Updates, key renewal and troubleshooting are in [Operations](operations.md); the bot's
optional settings are in [Setup → Bot settings](setup.md#bot-settings).

## Installing from your own computer

The same command works from a Mac, Linux or Windows (WSL) terminal instead of Cloud Shell. Install
first:

- [Google Cloud CLI](https://cloud.google.com/sdk/docs/install)
- Python 3.10+ and git

and sign in once before running the installer:

```bash
gcloud auth login && gcloud auth application-default login
```

Secret values never go into `terraform.tfvars` or Terraform state; Terraform only manages the
secret containers. The settings file `terraform/terraform.tfvars` stays on the machine you installed
from; if it is lost, the installer restores it from the running bot.
