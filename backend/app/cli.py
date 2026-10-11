"""Maintenance commands.

    python -m app.cli reset-password          # prompts for a new admin password
    python -m app.cli snapshot                # write a database snapshot now
    python -m app.cli load-sample-data        # add fictional sample data
"""

import argparse
import getpass
import sys

from sqlalchemy import select

from . import backup
from .auth import ensure_admin, hash_password
from .db import SessionLocal, run_migrations
from .models import AdminUser
from .sample_data import load_sample_data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("reset-password", help="set a new admin password")
    sub.add_parser("snapshot", help="write a database snapshot")
    sub.add_parser("load-sample-data", help="add fictional persons and events")
    args = parser.parse_args(argv)

    run_migrations()
    with SessionLocal() as db:
        if args.command == "reset-password":
            ensure_admin(db)
            pw = getpass.getpass("Nieuw wachtwoord: ")
            if len(pw) < 8 or pw != getpass.getpass("Herhaal: "):
                print("Wachtwoorden verschillen of zijn korter dan 8 tekens.", file=sys.stderr)
                return 1
            user = db.scalar(select(AdminUser).limit(1))
            user.password_hash = hash_password(pw)
            db.commit()
            print("Wachtwoord gewijzigd. Bestaande sessies zijn afgemeld.")
        elif args.command == "snapshot":
            path = backup.snapshot("manual")
            print(path or "Geen SQLite-database gevonden")
        elif args.command == "load-sample-data":
            print(f"{load_sample_data(db)} records toegevoegd")
    return 0


if __name__ == "__main__":
    sys.exit(main())
