#!/usr/bin/env sh
# 以脚本所在目录为工作目录，并将临时文件保留在项目内
set -eu
cd "$(dirname "$0")"
mkdir -p tmp
export TMPDIR="$PWD/tmp"
exec python3 -B app.py "$@"
