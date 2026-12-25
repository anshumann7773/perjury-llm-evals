#!/usr/bin/env bash
# Run every judge on a Colab GPU (T4 is enough, about an hour and a half). Results: results/scores/*.jsonl
#   bash studies/colab.sh
set -euo pipefail
cd "$(dirname "$0")/.."

PORT=8090  # Colab itself uses 8080
declare -A MODELS=(
  [qwen3.5-4b]=unsloth/Qwen3.5-4B-GGUF/Qwen3.5-4B-Q4_0.gguf
  [gemma-4-e4b]=unsloth/gemma-4-E4B-it-GGUF/gemma-4-E4B-it-Q4_0.gguf
  [granite-guardian-4.1-8b]=ibm-granite/granite-guardian-4.1-8b-GGUF/granite-guardian-4.1-8b-Q4_0.gguf
)
ORDER=(qwen3.5-4b gemma-4-e4b granite-guardian-4.1-8b)

pip install -q -e . lettucedetect
[ -f data/items.jsonl ] || python studies/items.py

# A ready-made llama.cpp from conda-forge, because compiling it on Colab takes 20 minutes
if [ ! -x data/mamba/envs/llama/bin/llama-server ]; then
  curl -fsSL https://conda.anaconda.org/conda-forge/linux-64/micromamba-2.10.0-1.tar.bz2 | tar xj -C data bin/micromamba
  MAMBA_ROOT_PREFIX=$PWD/data/mamba CONDA_OVERRIDE_CUDA=12.9 data/bin/micromamba create -y -q -n llama \
    -c conda-forge --override-channels 'llama.cpp=13636=cuda129*'
fi

python studies/judge_lettuce.py

for judge in "${ORDER[@]}"; do
  path=${MODELS[$judge]}
  file=data/${path##*/}
  [ -f "$file" ] || curl -fsSL --retry 5 -o "$file" "https://huggingface.co/${path%/*}/resolve/main/${path##*/}"
  data/mamba/envs/llama/bin/llama-server -m "$file" --port $PORT -ngl 99 -c 32768 -np 4 -ub 2048 -b 2048 --jinja \
    --reasoning-budget 0 > "data/$judge.log" 2>&1 &
  server=$!
  until curl -fs "http://localhost:$PORT/health" > /dev/null; do
    kill -0 $server || { tail "data/$judge.log"; exit 1; }
    sleep 2
  done
  python studies/judge_all.py "$judge" --url "http://localhost:$PORT/v1"
  kill $server
  wait $server || true
  rm "$file"
done
