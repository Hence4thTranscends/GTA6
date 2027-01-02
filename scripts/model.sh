#!/usr/bin/env bash
set -euo pipefail
mkdir -p "$RUNNER_TEMP/editor"
cd "$RUNNER_TEMP/editor"
curl -fsSL --retry 2 https://github.com/ggml-org/llama.cpp/releases/download/b7580/llama-b7580-bin-ubuntu-x64.tar.gz -o llama.tar.gz
echo '15b10ab7d51c30b3405a0e00e3d16249d6778b0fd6270057cba80ec1ce01f8aa  llama.tar.gz' | sha256sum -c -
tar xzf llama.tar.gz
curl -fsSL --retry 2 https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/bc640142c66e1fdd12af0bd68f40445458f3869b/Qwen3-4B-Q4_K_M.gguf -o editor.gguf
echo '7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5  editor.gguf' | sha256sum -c -
server=$(find "$PWD" -name llama-server -type f | head -1)
export LD_LIBRARY_PATH="$(dirname "$server")"
"$server" -m editor.gguf -c 8192 -np 1 --host 127.0.0.1 --port 8089 >model.log 2>&1 &
pid=$!
for i in {1..90}; do
  if curl -fs http://127.0.0.1:8089/health; then exit 0; fi
  kill -0 "$pid" || break
  sleep 1
done
tail model.log
exit 1
