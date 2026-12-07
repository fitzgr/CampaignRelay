"""Manage the offline Growth Advisor evidence store without printing private data."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from campaignrelay.private_evidence import assess, delete, import_artifact, purge  # noqa: E402
from campaignrelay.private_evidence_files import initialize  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    commands.add_parser("purge")
    for name in ("import", "assess", "delete"):
        command = commands.add_parser(name)
        command.add_argument("--tenant", required=True)
        command.add_argument("--application", required=True)
        if name == "import":
            command.add_argument("approval")
        if name == "delete":
            command.add_argument("fingerprint")
    args = parser.parse_args()
    root = ROOT / ".tokens" / "growth-advisor-private"
    now = datetime.now(timezone.utc)
    try:
        if args.command == "init":
            root.parent.mkdir(exist_ok=True)
            initialize(root)
            print("Private inbox and approval folder initialized.")
        elif args.command == "import":
            import_artifact(root, args.approval, args.tenant, args.application, now,
                            clock=lambda: datetime.now(timezone.utc))
            print("Approved evidence imported.")
        elif args.command == "assess":
            assess(root, args.tenant, args.application, now)
            print("Private assessment saved in the protected local store.")
        elif args.command == "delete":
            delete(root, args.tenant, args.application, args.fingerprint, now)
            print("Scoped evidence deleted.")
        else:
            print(f"Expired evidence removed: {purge(root, now)}")
    except (KeyError, IndexError, AttributeError, OSError, TypeError, ValueError, ArithmeticError, RecursionError,
            sqlite3.Error, subprocess.SubprocessError):
        print("Private evidence command stopped. Check local access, schema, scope, approval and retention.",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
