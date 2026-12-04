#!/usr/bin/env bash
# Start the Hindi dubbing web app locally.
#   ./app/run.sh            -> http://127.0.0.1:8410
#   ./app/run.sh 9000       -> custom port
set -euo pipefail
cd "$(dirname "$0")/.."

PORT="${1:-8410}"

export HF_HUB_OFFLINE=1
export TOKENIZERS_PARALLELISM=false
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-4}"
export DUB_CPU_THREADS="${DUB_CPU_THREADS:-4}"

exec ./venvs/dubbing/bin/python -m uvicorn app.server:app \
  --host 127.0.0.1 --port "$PORT" --log-level info
