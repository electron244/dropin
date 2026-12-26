"""Maintenance commands.

python manage.py migrate                                 create or update the database
python manage.py seed-demo                               add fictional people and activity to an empty database
python manage.py add-campus "Name" [--domain uni.edu]    add a campus; a domain limits it to matching emails
python manage.py reset-password USERNAME                 set a temporary password for someone locked out
"""
import argparse
import secrets
import sys

from sqlalchemy import func, select

from auth import hash_password
from database import write_session
from library import sync_library
from migrate import migrate
from models import AuthSession, Campus, User

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["migrate", "seed-demo", "add-campus", "reset-password"])
    parser.add_argument("name", nargs="?", default="")
    parser.add_argument("--domain", default="")
    args = parser.parse_args()
    migrate()
    with write_session() as db:
        if args.command == "migrate":
            print("Database is up to date.")
        elif args.command == "seed-demo":
            sync_library(db)
        elif args.command == "add-campus":
            if len(args.name.strip()) < 2:
                sys.exit('Give the campus a name, for example: python manage.py add-campus "North College"')
            if db.scalar(select(Campus.id).where(func.lower(Campus.name) == args.name.strip().lower())):
                sys.exit("That campus already exists.")
            db.add(Campus(name=args.name.strip(), email_domain=args.domain.lstrip("@").lower()))
            db.commit()
            print("Added.")
        elif args.command == "reset-password":
            user = db.scalar(select(User).where(func.lower(User.username) == args.name.lower()))
            if user is None:
                sys.exit("No account uses that username.")
            temp = secrets.token_urlsafe(9)
            user.password_hash, user.failed_logins, user.locked_until = hash_password(temp), 0, None
            for s in db.scalars(select(AuthSession).where(AuthSession.user_id == user.id)):
                db.delete(s)
            db.commit()
            print(f"Temporary password: {temp}")
    if args.command == "seed-demo":
        from seed import seed

        seed()
