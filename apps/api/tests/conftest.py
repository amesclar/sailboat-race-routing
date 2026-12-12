"""Test settings applied before any module builds the application.

`app.main` creates an application at import time, and a bare one would open the development
database file. Pointing `DATABASE_URL` at a memory database first keeps the suite off the disk.
"""

import os

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
