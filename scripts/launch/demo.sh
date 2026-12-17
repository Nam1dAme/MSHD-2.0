#!/usr/bin/env sh
# 演示模式使用单独的演示数据库
set -eu
exec "$(dirname "$0")/start.sh" --demo "$@"
