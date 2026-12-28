#!/usr/bin/env bash
set -euo pipefail
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pyright
uv run --locked python manage.py makemigrations --check --dry-run
uv run --locked pytest -q
