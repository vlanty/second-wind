#!/usr/bin/env python3
"""Installs Second Wind, or brings an installation up to date. Standard library only.

  python3 scripts/setup.py             the whole installation; safe to run again after any stop
  python3 scripts/setup.py config      only choose the project and write terraform/terraform.tfvars
  python3 scripts/setup.py secrets     fill in missing keys; --update NAME replaces one
  python3 scripts/setup.py webhook     point Telegram at the deployed bot again
  python3 scripts/setup.py refresh     (own server) put the files of this version beside the keys

  --platform gcp|vps   where the bot runs (asked when not given)
  --dir FOLDER         (own server) where the settings are kept, default ~/second-wind

In Google Cloud keys go straight to the secret store: never shown, written to a file, put into the
deployment settings or state, or passed on a command line. On your own server they go to the `.env`
file in the installation folder, which only you can read.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from installer import core, wizard  # noqa: E402
from installer.clouds import CLOUDS  # noqa: E402
from installer.sources import SOURCES  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def _cloud(ui: core.UI, key: str | None = None, args=None):
    key = key or next(iter(CLOUDS))
    if key == "vps":
        directory = Path(args.dir).expanduser() if args is not None and args.dir else None
        cloud = CLOUDS[key](ui=ui, root=ROOT, directory=directory)
    else:
        cloud = CLOUDS[key](ui=ui, root=ROOT)
    cloud.preflight()
    return cloud


def cmd_install(args, ui: core.UI) -> None:
    cloud = _cloud(ui, args.platform or wizard.choose_cloud(ui), args)
    core.run_steps(wizard.build_steps(cloud, list(SOURCES.values()), ui), ui, resume=getattr(cloud, "RESUME", None))
    ui.say("\n" + getattr(cloud, "DONE", "Done. Send your bot /start in Telegram, then /status and /today."))


def cmd_config(args, ui: core.UI) -> None:
    _cloud(ui, args.platform, args).settings(lambda: wizard.choose_models(ui))


def cmd_secrets(args, ui: core.UI) -> None:
    cloud = _cloud(ui, args.platform, args)
    specs = wizard.secret_specs(cloud.llm_vendors(), list(SOURCES.values()), ui, core.http,
                                polling=getattr(cloud, "POLLING", False))
    unknown = set(args.update) - {s.name for s in specs}
    if unknown:
        raise core.Abort(f"unknown secret: {', '.join(sorted(unknown))} (known: {', '.join(s.name for s in specs)})")
    for spec in specs:
        core.collect_secret(ui, cloud.secrets, spec, update=spec.name in args.update)


def cmd_webhook(args, ui: core.UI) -> None:
    wizard.connect_telegram(_cloud(ui, args.platform, args), ui, core.http)


def cmd_refresh(args, ui: core.UI) -> None:
    _cloud(ui, "vps", args).refresh()


def _where(p: argparse.ArgumentParser) -> None:
    p.add_argument("--platform", choices=sorted(CLOUDS), help="where the bot runs")
    p.add_argument("--dir", help="(own server) the installation folder")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    _where(ap)
    ap.set_defaults(fn=cmd_install)
    sub = ap.add_subparsers(dest="cmd")
    _where(sub.add_parser("config", help="project, region, schedule, AI models"))
    sub.choices["config"].set_defaults(fn=cmd_config)
    p = sub.add_parser("secrets", help="fill in keys")
    _where(p)
    p.add_argument("--update", nargs="*", default=[], help="replace these secrets (for example, after a new key)")
    p.set_defaults(fn=cmd_secrets)
    _where(sub.add_parser("webhook", help="set the Telegram webhook"))
    sub.choices["webhook"].set_defaults(fn=cmd_webhook)
    p = sub.add_parser("refresh", help="own server: the files of this version, keys untouched")
    p.add_argument("--dir", help="the installation folder")
    p.set_defaults(fn=cmd_refresh, platform="vps")
    return ap


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    try:
        args.fn(args, core.UI())
    except (core.Abort, core.NetworkError) as e:
        sys.exit(f"\n{e}")
    except (KeyboardInterrupt, EOFError):
        sys.exit(f"\nStopped. {core.RESUME}")


if __name__ == "__main__":
    main()
