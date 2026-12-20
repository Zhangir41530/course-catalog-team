#!/bin/sh
# Container start: migrations, demo data, then one uvicorn process (DEP-01).
set -e
python -c "import app.config"   # exits with a clear message if a variable is missing
alembic upgrade head
python seed.py
python reindex.py   # AI-05: vectors for new or changed courses; never stops the start
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1 --proxy-headers --forwarded-allow-ips='*'
