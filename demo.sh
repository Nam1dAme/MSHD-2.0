#!/usr/bin/env sh
# 演示模式使用单独的演示数据库
set -eu
cd "$(dirname "$0")"
exec ./start.sh --demo "$@"
