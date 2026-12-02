# Get a server

[← Back to README](../README.md)

Second Wind on your own server needs a small computer that is always on and runs Linux. This page
says what to get and how to connect to it. Skip it if you already have one.

## What you need

| | Enough for one person |
|---|---|
| System | Ubuntu 24.04 LTS (Debian 12 also works); a Mac with macOS works too |
| Memory | 2 GB (1 GB is too little for the database, the bot and the data loading together) |
| Disk | 20 GB |
| Processor | 1 core; Intel/AMD and ARM both work |
| Network | internet access; nothing has to be opened to the internet, the bot fetches its messages from Telegram |

A VPS (virtual private server) is a small computer that you rent by the month and use over the
internet. Any provider that rents a VPS with Ubuntu will do; choose by price and by a region close to
you. This page does not recommend any company.

A computer at home works too (a spare PC, a mini PC, a Mac mini, a Raspberry Pi 4 or newer), as long as
it stays on all the time. For a Mac see [macOS](install-vps.md#a-mac). Website hosting ("shared hosting") does not: you need to be able to install Docker.

## Connect to it

The provider gives you the address of the server, a user name (often `root` or `ubuntu`) and a
password or an SSH key. You connect with SSH from the terminal of your own computer (a Mac: Terminal;
Windows 10 and 11: PowerShell):

```bash
ssh USER@SERVER_ADDRESS
```

Replace `USER` and `SERVER_ADDRESS` with what the provider gave you. The first time, it asks whether
to trust the server: type `yes`. Then type the password; nothing is shown while you type. When a line
ending in `#` or `$` appears, you are on the server: what you type now runs there.

## Keep it safe

- Use the server for Second Wind only: it will hold your health data and your keys.
- Do not share the password. If the provider offers to log in with an SSH key instead of a password,
  prefer that.
- Install the system updates the provider suggests; the server stays on the internet all the time.

## Next

[Install on your own server](install-vps.md)
