# Add a second model

[← Back to README](../README.md)

Vita can keep two or three AI models ready: Claude, OpenAI and Gemini. **The first one in the list
answers.** The others wait: the bot does not switch by itself, even when the first one is
unavailable. You change the order yourself, as described below. A switch in the bot is in development.

Your data, the chat and the settings stay as they are.

- [What you need](#what-you-need)
- [In Google Cloud](#in-google-cloud)
- [On your own server](#on-your-own-server)
- [Change which model answers](#change-which-model-answers)

## What you need

| Model | In Google Cloud | On your own server |
|---|---|---|
| Claude | [a Claude key](claude-key.md) | [a Claude key](claude-key.md) |
| OpenAI | [an OpenAI key](openai-key.md) | [an OpenAI key](openai-key.md) |
| Gemini | no key: it is paid through your Google Cloud project | [a Gemini key](gemini-key.md) with billing |

> [!IMPORTANT]
> An install with Gemini is for adults only: see [Google's terms](setup.md#what-you-need-in-any-case).

## In Google Cloud

1. Open the folder you installed from (in Cloud Shell: your home folder) and get the newest version:

```bash
cd second-wind && git pull
```

2. Make sure the settings file is there. If it was lost, this restores it from the running bot; if it
   exists, nothing changes:

```bash
python3 scripts/setup.py config
```

3. Open the file:

```bash
nano terraform/terraform.tfvars
```

4. Find the line `llm_vendors` or add it, and list the models, the one that answers first. For
   example, Claude answers and Gemini is the second:

```hcl
llm_vendors = ["claude", "gemini"]
```

   The names are `"claude"`, `"openai"` and `"gemini"`. Save with Ctrl+O and Enter, leave with Ctrl+X.

5. Run the installer:

```bash
python3 scripts/setup.py
```

It shows the changes and asks before applying them, then asks only for the key that is missing. For
Gemini it asks for no key: it turns on Vertex AI in your project, lets the bot call the models there
and checks with one tiny request that Gemini answers. The bot is updated to the newest version at the
same time.

## On your own server

> [!NOTE]
> Gemini needs a version newer than 0.1.0. Run `second-wind update` first.

1. Open the settings file in the installation folder:

```bash
nano ~/second-wind/.env
```

2. Find the line `LLM_VENDORS` and list the models with a comma, the one that answers first. Do not
   change the other lines:

```ini
LLM_VENDORS=claude,gemini
```

   The names are `claude`, `openai` and `gemini`. Save with Ctrl+O and Enter, leave with Ctrl+X.

3. Enter the key of the new model. For Gemini:

```bash
second-wind key gemini_api_key
```

   For OpenAI the name is `openai_api_key`, for Claude `anthropic_api_key`. The key is checked at once
   and is not shown.

4. Apply the new settings:

```bash
second-wind update
```

This also makes a copy of your data and installs the newest released version.

## Change which model answers

Put another model first in the same line and apply it the same way: `python3 scripts/setup.py` in
Google Cloud, `second-wind update` on a server. Keys that are already stored are not asked for again.

If you do not want a model to answer any more, just do not put it first: a model that waits costs
nothing.

If you chose models for single tasks (`bot_models` in Google Cloud, `MODEL_…` on a server), a name of
another vendor's model is ignored, and the default of the model that answers is used. See
[Setup → Bot settings](setup.md#bot-settings).

To check, ask Vita a question in your own words, for example "how was my night?". Commands with
numbers, such as `/today`, do not use AI, so they do not show whether the model works.
