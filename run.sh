#!/bin/sh
# Начало кода OpenAI Codex
dir=$(dirname "$0")
case "$1" in
    --variant) exec python3 "$dir/common.py" ;;
    2.1) file=linear.py ;;
    2.2) file=bch.py ;;
    2.3) file=channel.py ;;
    *) echo "Использование: ./run.sh 2.1|2.2|2.3 аргументы ... или ./run.sh --variant" >&2; exit 1 ;;
esac
shift
exec python3 "$dir/$file" "$@"
# Конец кода OpenAI Codex
