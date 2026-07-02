from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cb_assessment.db import setup_database


def main() -> None:
    setup_database()
    print("Database schema and seed data are ready.")


if __name__ == "__main__":
    main()
