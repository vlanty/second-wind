# Get a Claude key

[← Back to README](../README.md)

Claude is the AI model that writes Vita's answers. The bot talks to it through the Anthropic API,
which is paid by use and needs its own key. It takes about five minutes.

> [!NOTE]
> A Claude.ai subscription (Pro, Max) is a separate product and does not include API access: the
> API is paid separately, in the Anthropic Console.

## Get the key

1. Open [console.anthropic.com](https://console.anthropic.com/) and sign up with your email or a
   Google account. If asked for an organisation name, any name will do, for example your own.
2. Open **Billing** and add credit with a card. Credit is prepaid: when it runs out, the bot simply
   stops answering questions and reviews (commands with numbers keep working). Automatic top-up can
   stay off.
3. Optional: in **Limits**, set a monthly spending limit, for example $5, so that the bill can
   never surprise you. The bot also has its own daily limit.
4. Open **API Keys**, press **Create Key**, name it `second-wind` and copy the key. It starts with
   `sk-ant-` and is shown only once; if you lose it, create a new one.

> [!CAUTION]
> Whoever has the key can spend your credit. Do not send it to anyone and do not paste it anywhere
> except the installer. If it leaks, delete it in **API Keys** and store a new one, see
> [Operations → Claude key](operations.md#claude-key).

## What it costs

An answer costs about 1–2 cents, so $5 of credit lasts about three months of everyday use. Commands
with numbers (`/today`, `/week` and others) use no AI and cost nothing. See
[Setup → What it costs](setup.md#what-it-costs).
