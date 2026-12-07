# Setup

[← Back to README](../README.md)

Second Wind is meant to be installed by anyone, for themselves: your own bot, your own data, your
own cloud. You do not need to be a developer; you need about an hour, a few accounts and the
ability to copy commands.

- [Where it can run](#where-it-can-run)
- [What you need in any case](#what-you-need-in-any-case)
- [What it costs](#what-it-costs)
- [Data sources](#data-sources)
- [Bot settings](#bot-settings)

## Where it can run

| Platform | Status | Guide |
|---|---|---|
| Google Cloud | ✅ ready | [Install in Google Cloud](install-gcp.md): one command, `scripts/setup.py` |
| Your own server (VPS) | ✅ ready | [Install on your own server](install-vps.md): one command, `install.sh` |

Other clouds are planned too (see [README](../README.md#where-it-runs)).

## What you need in any case

Whatever the platform, the bot needs three things from you:

1. **A Telegram bot.** You create it yourself in a minute with @BotFather; it gets a token
   ([how](telegram-bot.md)).
2. **An API key for the AI model** that writes the answers: Claude (Anthropic), OpenAI or Gemini
   (Google). The API is paid by use, so the account needs a few dollars of credit
   ([Claude key](claude-key.md), [OpenAI key](openai-key.md), [Gemini key](gemini-key.md)). Gemini in
   Google Cloud needs no key: the bot reaches it through Vertex AI in your own project.
3. **Access to your data:** for Garmin, a personal API key (see [Data sources](#data-sources)).

> [!NOTE]
> The installer asks which model answers: Claude (the default), OpenAI or Gemini. You can give it the
> key of a second one right away or [add it later](second-model.md). The first model answers; switching
> between them in the bot is in development.

> [!IMPORTANT]
> **Google's terms for Gemini.** Google's [service terms](https://cloud.google.com/terms/service-terms)
> forbid using its models for clinical purposes or as a substitute for medical advice, and in a
> service for people under 18. Vita is a training coach and sends you to a doctor at warning signs;
> an install with Gemini is for adults only. On a server keep billing on for the key's project (see
> [Get a Gemini key](gemini-key.md)).

All keys are stored only in your own cloud, in its secret store. They are never written to files,
to the repository or to logs.

## What it costs

- **Cloud:** a single-person install fits the Google Cloud free tier, so it is usually free. Google
  still asks for a payment card to enable billing.
- **AI model:** with Claude, about 1–2 cents per AI answer, so roughly $1–2 a month with everyday
  use; OpenAI's list prices for the default model are the same. The stronger model (the "max" mode
  and the "More" button) costs more, with OpenAI twice as much as with Claude. Gemini costs about
  1 cent per answer (about 1.5 from 2027, when Google's introductory price ends). Commands
  with numbers (`/today`, `/week` and others) do not use AI and cost nothing. See
  [How Vita answers](how-vita-answers.md).
- **Garmin and Telegram:** free.

## Data sources

You pick sources at setup (`data_sources` in `terraform.tfvars`). **Order = priority**: when two
sources have the same workout or the same day, the one listed first wins
(details in [How it works](how-it-works.md#merging-several-sources)).

| Source | Data | Credentials |
|---|---|---|
| `garmin` | activities (+ original .FIT), sleep, HRV, stress, Body Battery, resting HR, steps, VO2 max | Personal API key |

### Garmin Connect

Uses the official [Personal API](https://developer.garmin.com/gc-developer-program/personal/personal-api/)
([FAQ](https://developer.garmin.com/gc-developer-program/personal/personal-faq/)). It is for your
own data only, not for serving other users.

1. Create a key, step by step in [Get a Garmin key](garmin-key.md). It is shown once. Validity is
   30 / 90 / 180 days or 1 year; Garmin emails about a week before it expires.
2. Enter it when the install guide asks for secrets.

To check what your own account returns, run `python3 scripts/garmin_probe.py` with your key.
When the key expires, see [Operations → Garmin key](operations.md#garmin-key).

### Why there is no Strava

Strava's API Policy (in force since 1 June 2026) forbids using Strava data with AI applications,
including putting it into a model's context, combining it with other data, and storing it for more
than 7 days. A coach that reads your data with an AI model cannot follow those rules, so Strava is
not a source. Record workouts with your watch; Garmin already provides them.

### Changing sources later

Edit `data_sources`, then run `python3 scripts/setup.py`: it applies the change and asks for new keys. Secrets you no longer use go
to `retired_secrets`: they are kept and labelled `status=retired`, never deleted.

## Bot settings

Optional, in `terraform/terraform.tfvars`, then `python3 scripts/setup.py`:

| Variable | Default | What it does |
|---|---|---|
| `bot_language` | `""` | Language of menus, buttons and commands: `ru` or `en`. Empty = each user's Telegram app language (English if it's neither). Free-form answers always follow the language of the question. |
| `llm_vendors` | `["claude"]` | AI models of this installation: `"claude"`, `"openai"`, `"gemini"` (no key in Google Cloud). The first one answers. See [Adding a second model](second-model.md). |
| `bot_models` | `{}` | Model per task, e.g. `{ chat = "claude-opus-5-5" }`. Tasks: `chat` (free-form questions), `analysis` (`/coach` `/health` `/nutrition`) — default `claude-sonnet-5-5`, with OpenAI `gpt-6.2-sol`, with Gemini `gemini-3.8-flash`; `weekly`, `alerts`, `morning` (planned routine messages) — default `claude-haiku-5-5`, with OpenAI `gpt-6-luna`, with Gemini `gemini-3.5-flash-lite`. A name of the other vendor's model is ignored. |

Model names are never shown to bot users.

**Adding a language:** copy `secondwind/core/locales/en.json` to `<code>.json`, translate the values and keep
the keys.
