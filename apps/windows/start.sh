#!/bin/sh
cd "$(dirname "$0")" || exit 1
echo "愛翻譯（AI 翻譯）：http://127.0.0.1:8772 （手機區網加 --lan）"
exec python3 app.py "$@"
