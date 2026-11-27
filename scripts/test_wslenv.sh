#!/usr/bin/env bash
cd /mnt/c/Users/user/Desktop/futur1 || exit 1
export TESTVAR=hello
export DATABASE_URL="postgresql://support:support_pass@127.0.0.1:5433/ai_db"
WSLENV=TESTVAR:DATABASE_URL ./.venv/Scripts/python.exe -c "import os; print('TESTVAR=', os.getenv('TESTVAR')); print('DATABASE_URL=', os.getenv('DATABASE_URL'))"
