#!/usr/bin/env python3
"""Installs Second Wind, or brings an installation up to date. Standard library only.

  python3 scripts/setup.py             the whole installation; safe to run again after any stop
  python3 scripts/setup.py config      only choose the project and write terraform/terraform.tfvars
  python3 scripts/setup.py secrets     fill in missing keys; --update NAME replaces one
  python3 scripts/setup.py webhook     point Telegram at the deployed bot again

Keys go straight to the cloud's secret store: never shown, written to a file, put into the
deployment settings or state, or passed on a command line.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from installer import core, wizard  # noqa: E402
from installer.clouds import CLOUDS  # noqa: E402
from installer.models import MODELS  # noqa: E402
from installer.sources import SOURCES  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def _cloud(ui: core.UI, key: str | None = None):
    cloud = CLOUDS[key or next(iter(CLOUDS))](ui=ui, root=ROOT)
    cloud.preflight()
    return cloud


def cmd_install(_args, ui: core.UI) -> None:
    cloud_key, model_key = wizard.choose_modules(ui)
    cloud = _cloud(ui, cloud_key)
    core.run_steps(wizard.build_steps(cloud, MODELS[model_key], list(SOURCES.values()), ui), ui)
    ui.say("\nDone. Send your bot /start in Telegram, then /status and /today.")


def cmd_config(_args, ui: core.UI) -> None:
    _cloud(ui).settings()


def cmd_secrets(args, ui: core.UI) -> None:
    cloud = _cloud(ui)
    specs = wizard.secret_specs(next(iter(MODELS.values())), list(SOURCES.values()), ui, core.http)
    unknown = set(args.update) - {s.name for s in specs}
    if unknown:
        raise core.Abort(f"unknown secret: {', '.join(sorted(unknown))} (known: {', '.join(s.name for s in specs)})")
    for spec in specs:
        core.collect_secret(ui, cloud.secrets, spec, update=spec.name in args.update)


def cmd_webhook(_args, ui: core.UI) -> None:
    wizard.connect_telegram(_cloud(ui), ui, core.http)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.set_defaults(fn=cmd_install)
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("config", help="project, region, schedule").set_defaults(fn=cmd_config)
    p = sub.add_parser("secrets", help="fill in keys")
    p.add_argument("--update", nargs="*", default=[], help="replace these secrets (for example, after a new key)")
    p.set_defaults(fn=cmd_secrets)
    sub.add_parser("webhook", help="set the Telegram webhook").set_defaults(fn=cmd_webhook)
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
