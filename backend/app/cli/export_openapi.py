"""Write the OpenAPI schema to ``backend/openapi.json``: ``python -m app.cli.export_openapi``.

The frontend client is generated from that file (frontend ``npm run api:generate``), and the test
suite fails when the committed file is out of date. Pass ``--check`` to verify without writing.
"""

import argparse
import json
import os
import sys
from pathlib import Path

# Building the app needs settings, but the schema does not depend on them.
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://schema:schema@localhost/schema")

from app.main import app  # noqa: E402

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "openapi.json"


def render() -> str:
    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export the OpenAPI schema.")
    parser.add_argument("--check", action="store_true", help="fail if the file is out of date")
    args = parser.parse_args(argv)
    current = render()
    if args.check:
        if SCHEMA_PATH.read_text(encoding="utf-8") != current:
            print(
                "openapi.json is out of date: run python -m app.cli.export_openapi", file=sys.stderr
            )  # noqa: T201
            return 1
        return 0
    SCHEMA_PATH.write_text(current, encoding="utf-8", newline="\n")
    print(f"Wrote {SCHEMA_PATH}")  # noqa: T201
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
