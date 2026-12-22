"""Create a user from the command line:  uv run python create_user.py alice --role user"""
import argparse
import getpass
import sys

from backend import security, store

parser = argparse.ArgumentParser(description="Create a copilot user.")
parser.add_argument("username")
parser.add_argument("--role", choices=["user", "admin"], default="user")
args = parser.parse_args()

password = getpass.getpass("Password (min 10 characters): ")
if password != getpass.getpass("Repeat password: "):
    sys.exit("Passwords do not match.")
try:
    security.check_password_strength(password)
except ValueError as e:
    sys.exit(str(e))

store.init()
try:
    store.create_user(args.username, security.hash_password(password), args.role)
except Exception as e:
    sys.exit(f"Could not create the user: {e}")
print(f"Created {args.role} '{args.username}'.")
