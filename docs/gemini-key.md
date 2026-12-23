# Get a Gemini key

[← Back to README](../README.md)

Only if you chose Gemini (Google) as the model that answers, **on your own server**.

In the **Google Cloud** install no key is needed: the bot reaches Gemini through Vertex AI in your
own project, under its own account, and the installer checks once that it works. Skip this page.

On a server the bot uses the Gemini API with a key. It takes about ten minutes.

> [!IMPORTANT]
> The key must belong to a Google Cloud project **with billing**. With an unpaid key Google may use
> what the bot sends, your health data among it, to improve its products, and people may read it.
> The installer checks this and refuses an unpaid key. Keep billing on for as long as the bot uses
> the key: if billing is turned off later, the key quietly becomes unpaid again.

## Get the key

1. Open [aistudio.google.com](https://aistudio.google.com/) and sign in with your Google account.
2. Open the [API keys page](https://aistudio.google.com/api-keys), press **Create API key** and pick a
   project or make a new one. If your Google Cloud project is not in the list, add it first:
   **Dashboard** → **Projects** → **Import projects**.
3. Turn billing on for that project: next to the key choose **Set up billing**, or open
   [console.cloud.google.com → Billing](https://console.cloud.google.com/billing) and link the
   project to a billing account with a card. Set a budget there so that the bill can never surprise
   you. The bot also has its own daily limit. Google usually puts new
   accounts on prepay: buy credits on the [billing page](https://aistudio.google.com/billing) (**Buy
   credits**, usually at least $5); without them the key does not answer. Unused credits expire after
   a year.
4. Copy the key. If you lose it, create a new one.

The names of the menus change from time to time. Look for **API key** and **Billing**.

> [!CAUTION]
> Whoever has the key can spend money on your project. Enter it only into the installer. If it
> leaks, delete it in AI Studio and store a new one with `second-wind key gemini_api_key`.

## What it costs

An answer costs about 1 cent, a little less than with Claude; Google's introductory price for the
default model ends on 1 January 2027, after which it is about 1.5 cents. Commands with numbers
(`/today`, `/week` and others) use no AI and cost nothing. See
[Setup → What it costs](setup.md#what-it-costs).

The installer's check makes one tiny request to a model that has no free tier, a fraction of a cent.
