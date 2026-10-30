#!/bin/zsh
# Serve Gemma 4 E2B (mlx-community/gemma-4-e2b-it-4bit) as an OpenAI-compatible API on localhost.
# R3_MLX_MODEL_DIR: folder with the downloaded checkpoint. R3_MLX_PYTHON: venv with requirements-mlx.txt.
set -euo pipefail
: "${R3_MLX_MODEL_DIR:?Set R3_MLX_MODEL_DIR to the Gemma MLX checkpoint folder}"
PYTHON="${R3_MLX_PYTHON:-python3}"
exec "$PYTHON" -m mlx_vlm.server --model "$R3_MLX_MODEL_DIR" \
  --host 127.0.0.1 --port "${R3_MLX_PORT:-8081}" --max-tokens 4096 --max-num-seqs 1
