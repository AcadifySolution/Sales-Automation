#!/usr/bin/env python3
"""Run a local preview by default; external workflows require --live.

The preview reads CSV files only. It does not scrape, contact providers, send mail,
post content or update local state. It displays aggregate counts, not messages.
"""

import argparse
import csv
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

ROOT = Path(__file__).resolve().parent


def get_python() -> str:
    """Use the interpreter running this command and its installed dependencies."""
    return sys.executable


def run_module(module_file: str, extra_args: Optional[List[str]] = None) -> bool:
    """Run one explicitly selected live workflow and propagate process failure."""
    cmd = [get_python(), str(ROOT / module_file), *(extra_args or [])]
    print(f"Running {module_file}", flush=True)
    try:
        return subprocess.run(cmd, cwd=str(ROOT), check=False).returncode == 0
    except OSError as exc:
        print(f"Unable to start {module_file}: {exc}", file=sys.stderr)
        return False


def _count_rows(path: Path) -> Optional[int]:
    """Count local CSV rows without writing or contacting a service."""
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("CSV has no header")
        return sum(1 for _ in reader)


def preview(mode: str, leads: Path) -> int:
    """Display only local input counts and planned actions; never execute them."""
    print("OFFLINE PREVIEW: no provider calls, emails, posts, or file writes")
    print(f"Selected workflow: {mode}")
    if mode in {"full", "pipeline"}:
        try:
            count = _count_rows(leads)
        except (OSError, UnicodeError, csv.Error, ValueError) as exc:
            print(f"Cannot read leads CSV: {exc}", file=sys.stderr)
            return 1
        if count is None:
            print("Leads CSV not found; add a local CSV to preview input counts.")
        else:
            print(f"Local lead rows: {count} (not validated or contacted)")
    print("No messages generated and no delivery, CRM or publishing attempted.")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Sales workflow runner")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--scrape-only", action="store_true", help="Select lead scraping")
    action.add_argument("--pipeline-only", action="store_true", help="Select outreach pipeline")
    action.add_argument("--social-only", action="store_true", help="Select today's social posts")
    action.add_argument("--followup-only", action="store_true", help="Select follow-up emails")
    action.add_argument("--generate", action="store_true", help="Select calendar generation")
    action.add_argument("--clutch", action="store_true", help="Select Clutch draft generation")
    action.add_argument("--schedule", action="store_true", help="Select social scheduler")
    execution = parser.add_mutually_exclusive_group()
    execution.add_argument("--dry-run", action="store_true", help="Offline read-only preview (default)")
    execution.add_argument("--live", action="store_true", help="Run selected real workflows")
    parser.add_argument("--leads", type=Path, default=None,
                        help="Local CSV to inspect in preview only (default: data/leads.csv)")
    args = parser.parse_args(argv)
    if args.live and args.leads is not None:
        parser.error("--leads is only available in offline preview; live paths are configured by each engine")

    modes = {
        "scrape_only": "scrape", "pipeline_only": "pipeline", "social_only": "social",
        "followup_only": "followup", "generate": "generate", "clutch": "clutch",
        "schedule": "schedule",
    }
    mode = next((value for flag, value in modes.items() if getattr(args, flag)), "full")
    if not args.live:
        return preview(mode, args.leads if args.leads is not None else ROOT / "data" / "leads.csv")

    commands = {
        "scrape": [("engine/lead_scraper.py", [])],
        "pipeline": [("engine/pipeline.py", [])],
        "social": [("engine/social_manager.py", ["--publish-today"])],
        "followup": [("engine/followup_engine.py", [])],
        "generate": [("engine/social_manager.py", ["--generate"])],
        "clutch": [("engine/social_manager.py", ["--clutch"])],
        "schedule": [("engine/social_manager.py", ["--schedule"])],
        "full": [("engine/lead_scraper.py", []), ("engine/pipeline.py", []),
                 ("engine/social_manager.py", ["--publish-today"]),
                 ("engine/followup_engine.py", [])],
    }
    print("LIVE MODE: selected workflows can contact external services and modify data.", flush=True)
    for module, extra in commands[mode]:
        if not run_module(module, extra):
            print(f"Workflow stopped after {module} failed; later steps were not run.", file=sys.stderr)
            return 1
    print("Selected workflows completed. Inspect their reports for per-item results.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
