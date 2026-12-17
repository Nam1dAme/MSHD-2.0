#!/usr/bin/env sh
# 切换到项目根目录，并将临时文件保留在项目内
set -eu
cd "$(dirname "$0")/../.."
mkdir -p tmp
export TMPDIR="$PWD/tmp"
exec python3 -B -m mshd "$@"
