"""
Idempotent cloud startup helper.
Runs seed_data.run_seed() ONLY when the database has zero users,
so existing production/user data is never overwritten on restart.
"""

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from accounts.models import User
import seed_data


def main():
    user_count = User.objects.count()
    if user_count == 0:
        print("[STARTUP] Empty database detected — running initial seed_data.py...")
        seed_data.run_seed()
    else:
        print(f"[STARTUP] Database already initialized ({user_count} users) — skipping seed.")


if __name__ == "__main__":
    main()
