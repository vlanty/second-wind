# Install on your own server

[← Back to README](../README.md)

Second Wind needs a computer that stays switched on all the time: it fetches your watch data, answers you
in Telegram and keeps your data. "Your own server" only means that this computer is yours: you rent a
small one for a few dollars a month, or you use a Mac or a PC at home. You paste one command, answer a few
questions, and everything sets itself up. It takes about 15 minutes, most of it waiting.

You do not need to be technical. You will type in a window called a terminal, and this page shows how.

> [!TIP]
> If something stops, read the message and run the same command again: it continues where it
> stopped and keeps everything that is already there. Common problems are at the
> [end of this page](#if-something-goes-wrong).

- [Which computer will it run on](#which-computer-will-it-run-on)
- [Before you start](#before-you-start)
- [1. Create the bot and get the keys](#1-create-the-bot-and-get-the-keys)
- [2. Open a terminal on that computer](#2-open-a-terminal-on-that-computer)
  - [A terminal in one minute](#a-terminal-in-one-minute)
  - [A rented server](#a-rented-server)
  - [A Mac](#a-mac)
  - [A Windows PC](#a-windows-pc)
  - [A Linux computer](#a-linux-computer)
- [3. Run the command](#3-run-the-command)
- [4. Check](#4-check)
- [Every day](#every-day)
- [If something goes wrong](#if-something-goes-wrong)

## Which computer will it run on

Find your situation. Each answer leads to its own steps.

| Your situation | What to do |
|---|---|
| Nothing at home stays on all the time | [Rent a server](#a-rented-server): a small computer in a data centre. It works from any computer, Windows, Mac or Linux, and it is the usual choice. |
| A Mac that stays on at home | [Use the Mac](#a-mac) |
| A Windows PC that stays on at home | [Use the PC](#a-windows-pc): more steps, a one-time setup |
| A Linux computer or a Raspberry Pi at home | [Use it](#a-linux-computer) |

If you would rather click in a browser and type nothing at all, the
[Google Cloud install](install-gcp.md) needs no computer of your own.

## Before you start

You need:

- the computer from above ([Get a server](get-a-server.md) says what to rent);
- Telegram on your phone;
- an Anthropic (Claude), OpenAI or Google (Gemini) account with a few dollars of API credit (an answer
  costs about 1–2 cents);
- a Garmin Connect account with your watch data.

> [!IMPORTANT]
> Create a **new bot** for this install. A bot that already works somewhere else (for example in the
> [Google Cloud install](install-gcp.md)) would stop answering there: this install takes over its
> messages.

Your keys stay on that computer, in a file named `.env` that only you can read. (In the cloud install
they are kept in the cloud's own safe instead: see [Install in Google Cloud](install-gcp.md).)

## 1. Create the bot and get the keys

Do this on your phone and in a browser first, and keep the results at hand; the installer asks for them
and shows the same links:

- [Create a Telegram bot](telegram-bot.md): you get the bot's token;
- [Get a Claude key](claude-key.md), or [get an OpenAI key](openai-key.md) if you prefer OpenAI, or
  [get a Gemini key](gemini-key.md) for Gemini (only a key with billing is accepted);
- [Get a Garmin key](garmin-key.md).

## 2. Open a terminal on that computer

### A terminal in one minute

A terminal is a window where you type a command and press Enter, instead of clicking. You only paste
the command from this page, and the installer asks before it changes anything important.

- **To paste** a command: on a Mac press Cmd+V. In a Windows or Linux terminal press Ctrl+Shift+V, or
  right-click.
- **When you paste or type a key, nothing appears on the screen.** That is on purpose, so that nobody
  can read it over your shoulder. Paste it and press Enter.
- You can stop at any time with Ctrl+C, and start again with the same command.

### A rented server

1. Rent the server. [Get a server](get-a-server.md) says what to choose (Ubuntu 24.04, 2 GB of memory) and
   what the provider will give you: an address, a user name and a password.
2. On your own computer open a terminal (a Mac: Terminal; Windows: PowerShell) and connect, as
   [Get a server](get-a-server.md) shows.
3. When you see a line ending in `#` or `$`, you are on the server. Go on to step 3.

### A Mac

A Mac that stays on (a Mac mini is a good fit) works as the server.

1. Open Terminal: press Cmd+Space, type Terminal and press Enter.
2. Go on to step 3 and paste the command. If Docker (the program that runs everything) is not on the
   Mac, the command offers to install it with [Homebrew](https://brew.sh): Colima, a small engine that
   runs containers, and Docker's command line tools. It asks first and changes nothing before your yes.
   Without Homebrew it stops and sends you to Docker Desktop or OrbStack: install one of them, start it,
   and run the command again.
3. The programs run only while that engine runs, so after a restart of the Mac the engine has to start
   again. With Colima, run this once and it starts whenever you log in; with Docker Desktop, open it (it
   can start at login too):

```bash
brew services start colima
```

A sleeping Mac is a server that is off: in the energy settings of macOS stop it from sleeping by itself.

### A Windows PC

Windows runs this through WSL, a built-in way to run Linux inside Windows. The setup below is done once and
takes about 10 minutes plus a restart. If it feels like too much, renting a server or the
[Google Cloud install](install-gcp.md) is easier.

1. Open PowerShell as an administrator: open the Start menu, type PowerShell, right-click it and choose
   "Run as administrator".
2. Paste this and press Enter; restart Windows if it asks:

```powershell
wsl --install -d Ubuntu
```

3. Open **Ubuntu** from the Start menu and choose a user name and a password. Write the password down:
   nothing is shown while you type it.
4. In that Ubuntu window, go on to step 3 and paste the command there. The PC has to stay on and must not
   sleep. If Docker does not start in there, install Docker Desktop and turn on its WSL integration for
   Ubuntu.

### A Linux computer

1. Open a terminal (on Ubuntu: Ctrl+Alt+T).
2. Go on to step 3 and paste the command. If Docker is not on the computer, the command offers to
   install it with Docker's own official script, asks for your password for that, and changes nothing
   before your yes.

## 3. Run the command

In the terminal, paste this and press Enter:

```bash
curl -fsSL https://raw.githubusercontent.com/vlanty/second-wind/main/deploy/vps/install.sh | sh
```

The command is short and you can read it before running it. It checks that Docker is there, asks you the
questions below, starts everything and waits for the bot to answer. Text scrolls by for a few minutes;
that is normal.

| It asks | What to answer |
|---|---|
| Install Docker now? | `y`, only if Docker is not there yet |
| Which AI model answers | Enter for Claude, `2` for OpenAI, `3` for Gemini |
| A second model? | Enter: not now |
| the key of the model | paste it |
| the Garmin key | paste it |
| the bot's token | paste the one from BotFather |
| Is that you? | open the link it shows, press **Start** in Telegram, then answer `y` when the name is yours |

Every key is checked at once, so a wrong one is asked again. You never choose a database password: the
installer makes one up and keeps it. The bot answers only the chat you confirm.

At the end you see "Second Wind is running".

## 4. Check

In Telegram:

1. Send the bot `/start`: the menu appears.
2. After a few minutes `/status` shows when Garmin last synced.
3. `/today` shows your last workout and night; ask "how did I sleep?".

The first load takes the last 30 days.

## Every day

You do not have to do anything: it runs by itself.

- **Starting.** Everything starts again after a crash or a reboot of the computer (on Linux Docker starts
  by itself; on a Mac start Colima or Docker Desktop after a reboot).
- **Updates.** At night it looks for a newly released version, makes a copy of your data, updates, and
  checks that the bot comes up. If it does not, the previous version comes back and the bot tells you.
  After an update the bot also says so. To turn this off put `AUTO_UPDATE=off` into the `.env` file; it
  applies from the next `second-wind update`.
- **Copies.** A copy of your data is made every night and the last 7 are kept. `/backup` in the bot sends
  you the latest one (without the workout files and second-by-second streams: they come back from your
  watch). The file is not encrypted, and Telegram keeps what a bot sends on its servers: save it, then
  delete the message in the chat. Copies that stay on your computer need no `/backup` at all.
- **Messages from the bot.** It writes to you when a source keeps failing, when the Garmin key is
  rejected, when the disk of the computer is almost full or the database does not answer.

When you need to, type one of these in the terminal of that computer:

| Command | What it does |
|---|---|
| `second-wind status` | what is running, and whether the bot is healthy |
| `second-wind logs` | what the bot says; `second-wind logs collector -f` follows the data loading |
| `second-wind update` | makes a copy of your data, then updates to the newest released version |
| `second-wind key NAME` | enters a new key, for example when the Garmin key expires |
| `second-wind backup` | makes a copy of your data now |
| `second-wind restart` | restarts the programs |
| `second-wind uninstall` | removes the programs and keeps your data; `--delete-data` removes the data too |

## If something goes wrong

- **"needs a terminal".** Run the command in a terminal window, not from a script.
- **Docker is not running.** Start it (on a Mac: Colima or Docker Desktop) and run the command again.
- **The bot did not start.** `second-wind logs` shows why; a wrong token is the usual reason. Fix it
  with `second-wind key telegram_bot_token`.
- **No data after a while.** `/status` shows the last sync; `second-wind logs collector` shows the
  reason. A rejected Garmin key is replaced with `second-wind key garmin_personal_api_key`, see
  [Get a Garmin key](garmin-key.md).
- **You want to start over.** `second-wind uninstall --delete-data`, delete the installation folder, and
  run the command again.

More about updates, keys and troubleshooting: [Operations](operations.md).
