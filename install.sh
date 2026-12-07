#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SRC="$ROOT/src"

if [[ ! -f "$SRC/memtrace/__init__.py" ]]; then
  echo "错误：找不到源码目录 $SRC" >&2
  exit 1
fi

VERSION_CHECK='import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'
PYTHON_BIN="${AGENT_JOSHU_PYTHON:-}"

if [[ -n "$PYTHON_BIN" ]]; then
  if ! "$PYTHON_BIN" -c "$VERSION_CHECK" >/dev/null 2>&1; then
    echo "错误：AGENT_JOSHU_PYTHON 不是可用的 Python 3.10+：$PYTHON_BIN" >&2
    exit 1
  fi
else
  for candidate in python3 python; do
    if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c "$VERSION_CHECK" >/dev/null 2>&1; then
      PYTHON_BIN="$candidate"
      break
    fi
  done
fi

if [[ -z "${PYTHON_BIN:-}" ]]; then
  echo "错误：需要 Python 3.10+；可设置 AGENT_JOSHU_PYTHON 指向解释器" >&2
  exit 1
fi

PYTHON_SRC="$SRC"
case "$(uname -s)" in
  MINGW* | MSYS* | CYGWIN* | Windows_NT)
    PATH_SEP=";"
    if command -v cygpath >/dev/null 2>&1; then
      PYTHON_SRC="$(cygpath -w "$SRC")"
    fi
    ;;
  *) PATH_SEP=":" ;;
esac

export PYTHONPATH="$PYTHON_SRC${PYTHONPATH:+$PATH_SEP$PYTHONPATH}"
export PYTHONUTF8=1
export PYTHONIOENCODING=utf-8

exec "$PYTHON_BIN" -m memtrace bootstrap --agents auto --scope auto "$@"
