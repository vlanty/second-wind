# Install on your own server

[← Back to README](../README.md)

Second Wind on a server of your own: a small computer that is always on and runs Linux (rented, or at
home), or a Mac at home. You run one command, answer a few questions, and the bot, its database and the daily data loading start
by themselves and keep running. It takes about 15 minutes, most of it waiting.

> [!TIP]
> If something stops, read the message and run the same command again: it continues where it
> stopped and keeps everything that is already there. Common problems are at the
> [end of this page](#if-something-goes-wrong).

- [Before you start](#before-you-start)
- [1. Get a server](#1-get-a-server)
- [2. Create the bot and get the keys](#2-create-the-bot-and-get-the-keys)
- [3. Run the command](#3-run-the-command)
- [4. Check](#4-check)
- [Every day](#every-day)
- [macOS](#macos)
- [Windows](#windows)
- [If something goes wrong](#if-something-goes-wrong)

## Before you start

You need:

- a computer that stays on and runs Linux, or a Mac that stays on: see [Get a server](get-a-server.md) and
  [macOS](#macos);
- Telegram on your phone;
- an Anthropic (Claude) or OpenAI account with a few dollars of API credit (an answer costs about 1–2
  cents);
- a Garmin Connect account with your watch data.

> [!IMPORTANT]
> Create a **new bot** for this install. A bot that already works somewhere else (for example in the
> [Google Cloud install](install-gcp.md)) would stop answering there: the server takes over its
> messages.

The keys stay on your server, in the `.env` file in the installation folder, which only you can read.
In the cloud install they live in the cloud's secret store instead: see
[Install in Google Cloud](install-gcp.md).

## 1. Get a server

[Get a server](get-a-server.md) says what to rent (Ubuntu 24.04, 2 GB of memory), or what at home will
do, and how to connect to it with SSH. When you see the prompt of the server, you are ready.

## 2. Create the bot and get the keys

Keep these at hand for the next step; the installer asks for them and shows the same links:

- [Create a Telegram bot](telegram-bot.md): you get the bot's token;
- [Get a Claude key](claude-key.md), or [get an OpenAI key](openai-key.md) if you prefer OpenAI;
- [Get a Garmin key](garmin-key.md).

## 3. Run the command

On the server, paste this and press Enter:

```bash
curl -fsSL https://raw.githubusercontent.com/vlanty/second-wind/main/deploy/vps/install.sh | sh
```

The script is short and you can read it before running it. It checks that Docker is there (asking
before it installs anything), asks you the questions below, starts the programs and waits for the
bot to answer.

| It asks | What to answer |
|---|---|
| Install Docker now? | `y`, only if Docker is not there yet: the official Docker script is run with `sudo` |
| Which AI model answers | Enter for Claude, `2` for OpenAI |
| A second model? | Enter: not now |
| the key of the model | paste it (it is hidden) |
| the Garmin key | paste it (it is hidden) |
| the bot's token | paste the one from BotFather (it is hidden) |
| Is that you? | open the link it shows, press **Start** in Telegram, then answer `y` when the name is yours |

Every key is checked at once, so a wrong one is asked again. Nobody has to make up a database
password: the installer does, and keeps it. The bot answers only the chat you confirm.

At the end you see "Second Wind is running".

## 4. Check

In Telegram:

1. Send the bot `/start`: the menu appears.
2. After a few minutes `/status` shows when Garmin last synced.
3. `/today` shows your last workout and night; ask "how did I sleep?".

The first load takes the last 30 days.

## Every day

The command `second-wind` is in the terminal of the server:

| Command | What it does |
|---|---|
| `second-wind status` | what is running, and whether the bot is healthy |
| `second-wind logs` | what the bot says; `second-wind logs collector -f` follows the data loading |
| `second-wind update` | makes a copy of the database, then updates to the newest released version |
| `second-wind key NAME` | enters a new key, for example when the Garmin key expires |
| `second-wind backup` | makes a copy of the database now |
| `second-wind restart` | restarts the programs |
| `second-wind uninstall` | removes the programs and keeps your data; `--delete-data` removes the data too |

By itself, with nothing to do:

- **Starting.** Everything starts again after a crash or a reboot of the server (on Linux Docker starts by
  itself; on a Mac start Colima or Docker Desktop after a reboot).
- **Updates.** At night the server looks for a newly released version, makes a copy of the database,
  updates, and checks that the bot comes up. If it does not, the previous version comes back and the
  bot tells you. After an update the bot also says so. To turn this off put `AUTO_UPDATE=off` into the
  `.env` file; it applies from the next `second-wind update`.
- **Copies.** A copy of the database is made every night and the last 7 are kept. `/backup` in the
  bot sends you the latest one (without the workout files and second-by-second streams: they come back
  from your watch).
- **Messages from the bot.** It writes to you when a source keeps failing, when the Garmin key is
  rejected, when the disk of the server is almost full or the database does not
  answer.

## macOS

A Mac that stays on (a Mac mini is a good fit) works as the server. The command is the same: open
Terminal and paste it.

If Docker is not there, the script offers to install it with [Homebrew](https://brew.sh): Colima (a small
engine that runs containers) and Docker's command line tools. It asks first and changes nothing before your
yes. Without Homebrew it stops and sends you to Docker Desktop or OrbStack: install one of them, start it,
and run the command again.

Containers run only while the engine does, so after a restart of the Mac the engine has to start again.
With Colima, run this once and it starts at login; with Docker Desktop, open it (it can start at login too):

```bash
brew services start colima
```

A sleeping Mac is a server that is off: in the energy settings of macOS stop it from sleeping by itself.

## Windows

A server is Linux, so on Windows you use WSL (Linux inside Windows). Open PowerShell as an
administrator, run this once, and restart Windows if it asks:

```powershell
wsl --install -d Ubuntu
```

Then open **Ubuntu** from the Start menu, choose a user name and a password, and follow the steps
above inside that window, from step 3. The computer has to stay on. If Docker does not start there,
install Docker Desktop and turn on its WSL integration for Ubuntu.

## If something goes wrong

- **"needs a terminal".** Run the command in an interactive terminal (ssh), not inside a script.
- **Docker is not running.** Start it (on a Mac: Colima or Docker Desktop) and run the command again.
- **The bot did not become ready.** `second-wind logs` shows why; a wrong token is the usual reason.
  Fix it with `second-wind key telegram_bot_token`.
- **No data after a while.** `/status` shows the last sync; `second-wind logs collector` shows the
  reason. A rejected Garmin key is replaced with `second-wind key garmin_personal_api_key`, see
  [Get a Garmin key](garmin-key.md).
- **You want to start over.** `second-wind uninstall --delete-data`, delete the installation folder, and
  run the command again.

More about updates, keys and troubleshooting: [Operations](operations.md).
