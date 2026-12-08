"""Measure the data tools on the real model and data: does the model call a tool when <data> is not
enough, and only then? Costs about 0.25 USD per run.

    ANTHROPIC_API_KEY=... GCP_PROJECT=... BQ_DATASET=... OWNER_USER_ID=... python scripts/eval_tools.py [report.md]
    LLM_VENDORS=openai OPENAI_API_KEY=... python scripts/eval_tools.py [report.md]

--synthetic measures on a made-up athlete (scripts/synthetic_data.py), with no cloud. It is the
default for any vendor but Claude: real health data is sent to a new vendor only with --real-data.
"""

import os
import sys
import time
from datetime import date
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("TELEGRAM_BOT_TOKEN", "1:x")
from synthetic_data import SyntheticReader  # noqa: E402
from secondwind.adapters.llm import make_llm, vendor_list  # noqa: E402
from secondwind.apps.bot import handlers  # noqa: E402
from secondwind.core import assistant, tools  # noqa: E402

GOLDEN = Path(__file__).resolve().parent.parent / "secondwind" / "contracts" / "golden" / "tools.yaml"


def vendor() -> str:
    return vendor_list(os.environ.get("LLM_VENDORS", ""))[0]


def use_synthetic(args: list[str]) -> bool:
    if "--synthetic" in args:
        return True
    return vendor() != "claude" and "--real-data" not in args


def make_reader(synthetic: bool, today: date):
    if synthetic:
        return SyntheticReader(today)
    from secondwind.adapters.warehouse.bigquery_reader import BigQueryReader
    return BigQueryReader(os.environ["GCP_PROJECT"], os.environ["BQ_DATASET"], os.environ["OWNER_USER_ID"])


def main():
    args = sys.argv[1:]
    reports = [a for a in args if not a.startswith("--")]
    cases = yaml.safe_load(GOLDEN.read_text(encoding="utf-8"))["cases"]
    only = os.environ.get("ONLY")          # optional: a substring to run a subset
    cases = [c for c in cases if not only or any(o in c["text"] for o in only.split(";"))]
    synthetic = use_synthetic(args)
    data = "made-up data" if synthetic else "real data"
    print(f"vendor: {vendor()}, {data}")
    bq = make_reader(synthetic, date.today())
    context, llm = handlers._context(bq), make_llm(vendor())
    good, cost, out = 0, 0.0, [f"# Data tools on the real model ({vendor()}, {data}), {date.today()}\n"]
    for c in cases:
        used = []
        ts = tools.for_reader(bq, date.today())
        for t in ts:
            t.run = (lambda f, n: (lambda a: used.append(f"{n}{a}") or f(a)))(t.run, t.name)
        req = assistant.build_request(assistant.ASK_PROMPT, context, "chat", "ru", question=c["text"])
        start = time.monotonic()
        r = llm.run_tools(req, ts)
        secs = time.monotonic() - start
        ok = (r.tool_calls > 0) == (c["expect"] == "tool")
        if c.get("tool"):                  # this tool must be among the calls
            ok = ok and any(u.startswith(c["tool"]) for u in used)
        good += ok
        cost += r.cost_usd
        line = f"{'ok ' if ok else 'MISS'} {c['expect']:4} calls={r.tool_calls} ${r.cost_usd:.4f} {secs:.1f}s  {c['text']}"
        print(line, flush=True)
        out.append(f"\n## {c['text']}\n`{line}`\n\nTools: {used or '-'}\n\n{assistant.split_scope(r.text)[1]}\n")
    summary = f"{good}/{len(cases)} as expected, ${cost:.3f} in all"
    print(summary)
    if reports:
        Path(reports[0]).write_text("".join(out) + f"\n---\n{summary}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
