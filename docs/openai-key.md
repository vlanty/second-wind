# Get an OpenAI key

[← Back to README](../README.md)

Only if you chose OpenAI as the model that answers. The bot talks to it through the OpenAI API,
which is paid by use and needs its own key. It takes about five minutes.

> [!NOTE]
> A ChatGPT subscription is a separate product and does not include API access: the API is paid
> separately, on the OpenAI platform.

## Get the key

1. Open [platform.openai.com](https://platform.openai.com/) and sign up or sign in.
2. In **Billing**, add credit with a card. Credit is prepaid: when it runs out, the bot simply stops
   answering questions and reviews (commands with numbers keep working). Set a spending limit so
   that the bill can never surprise you. The bot also has its own daily limit.
3. In **API keys**, create a key, name it `second-wind` and copy it. It starts with `sk-` and is
   shown only once; if you lose it, create a new one.

The names of the menus on the platform change from time to time. Look for **Billing** and
**API keys**.

> [!CAUTION]
> Whoever has the key can spend your credit. Enter it only into the installer. If it leaks, delete
> it on the platform and store a new one, see [Operations → OpenAI key](operations.md#openai-key).

## What it costs

An answer costs about as much as with Claude: 1–2 cents. Commands with numbers (`/today`, `/week`
and others) use no AI and cost nothing. See [Setup → What it costs](setup.md#what-it-costs).

The bot asks OpenAI not to store its requests (`store=false`); OpenAI's own abuse-monitoring logs
follow its data policy.
