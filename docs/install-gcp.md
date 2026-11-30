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
  1–2 cents);
- a Garmin Connect account with your watch data.

The project in Google Cloud, everything inside it and the link to your billing account are made by
the installer, in your own Google account.

## 1. Create the Telegram bot

Your Vita is your own Telegram bot: you create it, and only you hold its key. Bots in Telegram
are made with another bot, @BotFather, the official one from Telegram.

### Create it

1. In Telegram, open [@BotFather](https://t.me/BotFather). Check the name: the real one has a blue
   check mark.
2. Press **Start** and send `/newbot`.
3. BotFather asks for a **name**: the one shown in chats, for example "Vita". It does not matter
   much: the bot later sets its own name to match your Telegram language ("Vita · Second Wind" or
   "Вита · Второе дыхание").
4. Then a **username**: the address of the bot, unique across Telegram. Latin letters, digits and
   underscores, ending in `bot`, for example `vita_coach_anna_bot`. If it is taken, try another.
5. BotFather replies with a message containing the **token**, a line like
   `123456789:AAH…`. Keep this message: the installer asks for the token in step 4.

> [!CAUTION]
> The token is the bot's password: whoever has it controls the bot. Do not send it to anyone or
> post it anywhere. If it leaks, revoke it in BotFather with `/revoke` and store the new one, see
> [Operations → Telegram bot token](operations.md#telegram-bot-token).

### Make it look like Vita (optional)

The installer gives a new bot Vita's picture (a picture you set yourself stays). The rest is in
BotFather, `/mybots` → your bot → **Edit Bot**:

- **Edit Description:** the text people see before pressing Start, for example "Vita, my AI coach:
  answers about my training, sleep and recovery from my watch data."

The command menu does not need setting up: the bot fills it in itself on start.

## 2. Get the AI model and Garmin keys

You need the key of one AI model: Claude or OpenAI. The installer can store both; the first one
answers (see [Setup](setup.md#what-you-need-in-any-case)). A second one can be
[added later](second-model.md).

### Claude key

Claude is the AI model that writes Vita's answers. The bot talks to it through the Anthropic API,
which is paid by use and needs its own key.

> [!NOTE]
> A Claude.ai subscription (Pro, Max) is a separate product and does not include API access: the
> API is paid separately, in the Anthropic Console.

1. Open [console.anthropic.com](https://console.anthropic.com/) and sign up with your email or a
   Google account. If asked for an organisation name, any name will do, for example your own.
2. Open **Billing** and add credit with a card. Credit is prepaid: when it runs out, the bot simply
   stops answering questions and reviews (commands with numbers keep working). $5 lasts about three months
   of everyday use. Automatic top-up can stay off.
3. Optional: in **Limits**, set a monthly spending limit, for example $5, so that the bill can
   never surprise you. The bot also has its own daily limit.
4. Open **API Keys**, press **Create Key**, name it `second-wind` and copy the key. It starts with
   `sk-ant-` and is shown only once; if you lose it, create a new one.

> [!CAUTION]
> Whoever has the key can spend your credit. Do not send it to anyone and do not paste it anywhere
> except the installer in step 4. If it leaks, delete it in **API Keys** and store a new one, see
> [Operations → Claude key](operations.md#claude-key).

### OpenAI key

Only if you chose OpenAI. The bot talks to it through the OpenAI API, which is paid by use and
needs its own key.

> [!NOTE]
> A ChatGPT subscription is a separate product and does not include API access: the API is paid
> separately, on the OpenAI platform.

1. Open [platform.openai.com](https://platform.openai.com/) and sign up or sign in.
2. In **Billing**, add credit with a card; set a spending limit so that the bill can never
   surprise you. The bot also has its own daily limit.
3. In **API keys**, create a key, name it `second-wind` and copy it. It is shown only once.

> [!CAUTION]
> Whoever has the key can spend your credit. Enter it only into the installer in step 4. If it
> leaks, delete it on the platform and store a new one, see
> [Operations → OpenAI key](operations.md#openai-key).

The bot asks OpenAI not to store its requests (`store=false`); OpenAI's own abuse-monitoring logs
follow its data policy.

### Garmin key

1. Open [connect.garmin.com → Personal API Token](https://connect.garmin.com/app/settings/personalApiToken).
2. Press **Create Key**, choose how long it is valid (up to a year) and copy the key. It is shown
   once.

Keep the keys at hand for step 4; do not paste them anywhere else.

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
| Which AI model answers | Enter for Claude, or `2` for OpenAI |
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
