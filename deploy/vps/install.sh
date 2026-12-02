#!/bin/sh
# Second Wind on your own server: the one command.
#
#   curl -fsSL https://raw.githubusercontent.com/vlanty/second-wind/main/deploy/vps/install.sh | sh
#
# What it does, in order: makes sure Docker is there (asking before it installs anything), asks you a few
# questions (the keys) in the installer container, starts the programs and waits for the bot. Run it again at
# any time: it continues where it stopped and keeps what is there. Read it first if you like: it is short.
set -eu

REPO="${SECOND_WIND_REPO:-ghcr.io/vlanty/second-wind}"
VERSION="${SECOND_WIND_VERSION:-stable}"
DIR="${SECOND_WIND_DIR:-${HOME:-/root}/second-wind}"
TTY="${SECOND_WIND_TTY:-/dev/tty}"
BIN="${SECOND_WIND_BIN:-/usr/local/bin}"
WAIT="${SECOND_WIND_WAIT:-300}"
GUIDE="https://github.com/vlanty/second-wind/blob/main/docs/install-vps.md"
AGAIN="curl -fsSL https://raw.githubusercontent.com/vlanty/second-wind/main/deploy/vps/install.sh | sh"

say() { printf '%s\n' "$*"; }
fail() { printf '\n%s\n' "$*" >&2; exit 1; }

# ---- the system ----------------------------------------------------------------------------------
OS="$(uname -s)"
case "$OS" in
  Linux|Darwin) ;;
  MINGW*|MSYS*|CYGWIN*)
    fail "This is Windows. Second Wind runs in Linux: install WSL (Ubuntu) and run this command there.
Step by step, in the Windows section: $GUIDE#a-windows-pc" ;;
  *) fail "$OS is not supported. Second Wind installs on Linux and macOS (Windows: through WSL, see $GUIDE#a-windows-pc)." ;;
esac

# The questions are asked on the terminal, even though this script itself may come through a pipe.
if ! (exec 3<"$TTY") 2>/dev/null; then
  fail "This installer asks questions, so it needs a terminal. Open a terminal on the server (ssh) and run the
command there, not from a script or a pipe without one."
fi
exec 3<"$TTY"

yes_no() {
  printf '%s ' "$1"
  answer=""
  read -r answer <&3 || answer=""
  case "$answer" in y|Y|yes|YES|Yes) return 0 ;; *) return 1 ;; esac
}

# ---- Docker --------------------------------------------------------------------------------------
DOCKER=""
find_docker() {
  DOCKER=""
  command -v docker >/dev/null 2>&1 || return 1
  if docker info >/dev/null 2>&1; then
    DOCKER="docker"
  elif [ -z "${SECOND_WIND_NO_SUDO:-}" ] && command -v sudo >/dev/null 2>&1 && sudo docker info >/dev/null 2>&1; then
    DOCKER="sudo docker"           # Docker works, but only with administrator rights for this user
  else
    return 2                       # installed, but not running (or not reachable)
  fi
}

install_docker() {
  case "$OS" in
    Linux)
      say "Docker is not installed on this computer. Second Wind runs in Docker."
      say "I can install it with Docker's own official script (https://get.docker.com). It needs administrator"
      say "rights (sudo) and installs Docker on this computer. Nothing else is changed."
      yes_no "Install Docker now? [y/N]" || fail "Nothing was installed or changed. Install Docker yourself
(https://docs.docker.com/engine/install/) and run this command again."
      if [ "$(id -u)" = 0 ]; then
        curl -fsSL https://get.docker.com | sh
      else
        curl -fsSL https://get.docker.com | sudo sh
      fi ;;
    Darwin)
      if command -v brew >/dev/null 2>&1; then
        say "Docker is not installed on this Mac. I can install it with Homebrew: Colima (a small engine that runs"
        say "containers) and Docker's command line tools. Nothing else is changed."
        yes_no "Install them now? [y/N]" || fail "Nothing was installed or changed. Install Docker Desktop or
OrbStack yourself and run this command again."
        brew install colima docker docker-compose
        colima start
      else
        fail "Docker is not installed on this Mac, and Homebrew is not here to install it for you.
Install Docker Desktop (https://www.docker.com/products/docker-desktop/) or OrbStack (https://orbstack.dev),
start it, and run this command again. Nothing was changed."
      fi ;;
  esac
}

status=0
find_docker || status=$?
if [ "$status" = 1 ]; then
  install_docker
  status=0
  find_docker || status=$?
fi
if [ "$status" != 0 ]; then
  fail "Docker is installed, but it is not running or this user may not use it. Start Docker (on a Mac: Colima or
Docker Desktop) and run this command again. Nothing was changed."
fi
say "✔ Docker is there"

if $DOCKER compose version >/dev/null 2>&1; then
  COMPOSE="$DOCKER compose"
elif command -v docker-compose >/dev/null 2>&1; then
  case "$DOCKER" in sudo*) COMPOSE="sudo docker-compose" ;; *) COMPOSE="docker-compose" ;; esac
else
  fail "Docker Compose is missing. Install the Docker Compose plugin (https://docs.docker.com/compose/install/)
and run this command again. Nothing was changed."
fi

# ---- the questions: the installer container writes the settings into the folder --------------------
mkdir -p "$DIR"
chmod 700 "$DIR"
say ""
say "Your settings and keys will be kept in $DIR (only you can read it)."
say "The installer asks for your AI model key, your Garmin key and your bot's token."
say ""
if ! $DOCKER run --rm -it --user "$(id -u):$(id -g)" -v "$DIR:/work" "$REPO/installer:$VERSION" \
    --platform vps --dir /work <"$TTY"; then
  fail "The installer stopped. Run the same command again to continue: nothing is repeated that was done.
$AGAIN"
fi

# ---- the everyday command ------------------------------------------------------------------------
HELPER="$DIR/second-wind"
COMMAND="$HELPER"
if [ -f "$HELPER" ]; then
  chmod 755 "$HELPER"
  if [ -w "$BIN" ]; then
    ln -sf "$HELPER" "$BIN/second-wind" && COMMAND="second-wind"
  elif [ -z "${SECOND_WIND_NO_SUDO:-}" ] && command -v sudo >/dev/null 2>&1; then
    say "Putting the command second-wind into $BIN (it may ask for your password)."
    sudo ln -sf "$HELPER" "$BIN/second-wind" && COMMAND="second-wind"
  fi
fi

# ---- start and wait ------------------------------------------------------------------------------
say ""
say "Starting the programs (the first time it downloads them: a few minutes)..."
$COMPOSE -f "$DIR/compose.yml" --project-directory "$DIR" up -d

say "Waiting for the bot to answer..."
waited=0
health=""
while [ "$waited" -lt "$WAIT" ]; do
  id="$($COMPOSE -f "$DIR/compose.yml" --project-directory "$DIR" ps -q bot 2>/dev/null || true)"
  if [ -n "$id" ]; then
    health="$($DOCKER inspect --format '{{.State.Health.Status}}' "$id" 2>/dev/null || true)"
    [ "$health" = "healthy" ] && break
  fi
  sleep 5
  waited=$((waited + 5))
done
if [ "$health" != "healthy" ]; then
  fail "The bot did not become ready in time. Look at what it says: $COMMAND logs
and what is running: $COMMAND status. You can run this command again."
fi

say ""
say "✔ Second Wind is running."
say ""
say "Next: open your bot in Telegram and send it /start. After a few minutes /status shows your data."
say "Everyday commands: $COMMAND status | logs | update | backup | key | uninstall"
