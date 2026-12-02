from __future__ import annotations
import argparse
import json
import sys

from .evaluate import run_eval
from .rag import ApiLens
from .server import serve


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="apilens")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("ask")
    a.add_argument("question")
    sub.add_parser("eval")
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=8000)
    args = p.parse_args(argv)
    lens = ApiLens.from_dir()
    if args.cmd == "ask":
        r = lens.ask(args.question)
        print(r.text)
        print("\n(기권)" if r.abstained else "\n근거: " + ", ".join(c.chunk_id for c in r.citations))
    elif args.cmd == "eval":
        print(json.dumps(run_eval(lens), ensure_ascii=False, indent=2))
    else:
        serve(lens, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
