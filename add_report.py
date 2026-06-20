#!/usr/bin/env python3
"""Wire a Markdown report (and optional PoC/evidence files) into the MarkdownReportServer manifest.

Copies the .md and any attachments into data/<id>/ and adds (or updates) the matching entry in
reports.json. Idempotent: re-running with the same id replaces that entry. Stdlib only.

Examples:
  python3 add_report.py report.md --label "Reflected XSS in /search"
  python3 add_report.py finding.md --id my-xss --label "XSS" --poc poc.py:"working exploit" --poc log.txt
  python3 add_report.py report.md --label "..." --reports ./reports.json --data ./data
"""
import argparse
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def slugify(name):
    s = re.sub(r"[^a-zA-Z0-9]+", "-", os.path.splitext(os.path.basename(name))[0]).strip("-").lower()
    return s or "report"


def main():
    ap = argparse.ArgumentParser(description="Add/update a report in reports.json for MarkdownReportServer.")
    ap.add_argument("markdown", help="path to the report .md file")
    ap.add_argument("--id", help="report id (default: slug of the .md filename)")
    ap.add_argument("--label", help="dropdown label (default: the id)")
    ap.add_argument("--poc", action="append", default=[], metavar="PATH[:DESC]",
                    help="attachment file, optionally 'path:description' (repeatable)")
    ap.add_argument("--reports", default=os.path.join(HERE, "reports.json"), help="path to reports.json")
    ap.add_argument("--data", default=os.path.join(HERE, "data"), help="data directory root")
    args = ap.parse_args()

    if not os.path.isfile(args.markdown):
        sys.exit(f"ERROR: markdown file not found: {args.markdown}")

    rid = args.id or slugify(args.markdown)
    if not re.fullmatch(r"[a-zA-Z0-9._-]+", rid):
        sys.exit(f"ERROR: invalid id {rid!r} (use letters, digits, '.', '_', '-')")
    label = args.label or rid

    dest_dir = os.path.join(args.data, rid)
    os.makedirs(dest_dir, exist_ok=True)

    # copy the report markdown
    shutil.copy2(args.markdown, os.path.join(dest_dir, "report.md"))

    # copy attachments, build poc entries (paths relative to the data dir)
    pocs = []
    for spec in args.poc:
        # split on the LAST ':' so paths with ':' (rare) still mostly work; desc is optional
        if ":" in spec and not os.path.isfile(spec):
            path, desc = spec.rsplit(":", 1)
        else:
            path, desc = spec, ""
        if not os.path.isfile(path):
            sys.exit(f"ERROR: poc file not found: {path}")
        fn = os.path.basename(path)
        shutil.copy2(path, os.path.join(dest_dir, fn))
        pocs.append({"filename": fn, "path": f"{rid}/{fn}", "desc": desc})

    entry = {"id": rid, "label": label, "path": f"{rid}/report.md", "pocs": pocs}

    # load existing manifest (tolerate missing/empty)
    reports = []
    if os.path.isfile(args.reports):
        try:
            with open(args.reports, encoding="utf-8") as f:
                reports = json.load(f)
            if not isinstance(reports, list):
                sys.exit(f"ERROR: {args.reports} is not a JSON array")
        except json.JSONDecodeError as e:
            sys.exit(f"ERROR: {args.reports} is not valid JSON: {e}")

    # replace existing entry with same id, else prepend (newest first)
    reports = [r for r in reports if r.get("id") != rid]
    reports.insert(0, entry)

    with open(args.reports, "w", encoding="utf-8") as f:
        json.dump(reports, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print(f"OK: wrote report '{rid}' ({len(pocs)} attachment(s))")
    print(f"  data:    {dest_dir}/")
    print(f"  manifest:{args.reports}")
    print("  reload the report server page to see it.")


if __name__ == "__main__":
    main()
