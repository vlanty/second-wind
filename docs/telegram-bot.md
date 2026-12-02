# Create a Telegram bot

[← Back to README](../README.md)

Your Vita is your own Telegram bot: you create it, and only you hold its key. Bots in Telegram are
made with another bot, @BotFather, the official one from Telegram. It takes about a minute.

## Create it

1. In Telegram, open [@BotFather](https://t.me/BotFather). Check the name: the real one has a blue
   check mark.
2. Press **Start** and send `/newbot`.
3. BotFather asks for a **name**: the one shown in chats, for example "Vita". It does not matter
   much: the bot later sets its own name to match your Telegram language ("Vita · Second Wind" or
   "Вита · Второе дыхание").
4. Then a **username**: the address of the bot, unique across Telegram. Latin letters, digits and
   underscores, ending in `bot`, for example `vita_coach_anna_bot`. If it is taken, try another.
5. BotFather replies with a message containing the **token**, a line like `123456789:AAH…`. Keep
   this message: the installer asks for the token.

> [!CAUTION]
> The token is the bot's password: whoever has it controls the bot. Do not send it to anyone or
> post it anywhere. If it leaks, revoke it in BotFather with `/revoke` and store the new one, see
> [Operations → Telegram bot token](operations.md#telegram-bot-token).

## Make it look like Vita (optional)

The installer gives a new bot Vita's picture (a picture you set yourself stays). The rest is in
BotFather, `/mybots` → your bot → **Edit Bot**:

- **Edit Description:** the text people see before pressing Start, for example "Vita, my AI coach:
  answers about my training, sleep and recovery from my watch data."

The command menu does not need setting up: the bot fills it in itself on start.

## Your chat

You do not need to look up any numbers. The installer shows a link with a one-time code: open it in
Telegram, press **Start**, then confirm in the terminal that the name it shows is yours.

The bot answers only that chat. Anyone can find a bot by its username, but yours gives other people
no answer.
