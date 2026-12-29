#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=${LECTURE_HOME:-"$HOME/.lecture-skills"}
if [ "${1:-}" != --uv-path ]; then
  case "${1:-}" in pipeline.py|listen.py|report.py|plan.py|export.py|align.py|render.py|transcribe.py|framing.py|runtime.py) ;; *) exit 2 ;; esac
  for py in python3 python; do
    if [ "$(uname -s)" = Darwin ] && [ "$(command -v "$py" || true)" = /usr/bin/python3 ] && ! xcode-select -p >/dev/null 2>&1; then continue; fi
    if command -v "$py" >/dev/null 2>&1 && "$py" -c 'import sys; assert sys.version_info >= (3,9)' 2>/dev/null; then
      script=$1; shift
      exec "$py" -B "$here/$script" "$@"
    fi
  done
fi
if command -v uv >/dev/null 2>&1; then
  tool=$(command -v uv)
else
  case "$(uname -s)-$(uname -m)" in
    Darwin-arm64) url='https://files.pythonhosted.org/packages/a6/8f/4399fa8b882bd7e0efffc829f73ab24d117d490a93e6bc7104a50282b854/uv-0.11.6-py3-none-macosx_11_0_arm64.whl'; expected='ffa5dc1cbb52bdce3b8447e83d1601a57ad4da6b523d77d4b47366db8b1ceb18' ;;
    Darwin-x86_64) url='https://files.pythonhosted.org/packages/52/db/d27519a9e1a5ffee9d71af1a811ad0e19ce7ab9ae815453bef39dd479389/uv-0.11.6-py3-none-macosx_10_12_x86_64.whl'; expected='5be013888420f96879c6e0d3081e7bcf51b539b034a01777041934457dfbedf3' ;;
    Linux-x86_64) url='https://files.pythonhosted.org/packages/5a/ee/e14fe10ba455a823ed18233f12de6699a601890905420b5c504abf115116/uv-0.11.6-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl'; expected='0b096311b2743b228df911a19532b3f18fa420bf9530547aecd6a8e04bbfaccd' ;;
    Linux-aarch64) url='https://files.pythonhosted.org/packages/32/07/5a12944c31c3dda253632da7a363edddb869ed47839d4d92a2dc5f546c93/uv-0.11.6-py3-none-manylinux_2_17_aarch64.manylinux2014_aarch64.musllinux_1_1_aarch64.whl'; expected='bfb107b4dade1d2c9e572992b06992d51dd5f2136eb8ceee9e62dd124289e825' ;;

    *) echo 'Unsupported architecture for automatic Python installation' >&2; exit 1 ;;
  esac
  tool="$root/uv-0.11.6"
  if [ ! -x "$tool" ]; then
    mkdir -p "$root"
    tmp=$(mktemp -d "$root/download.XXXXXX")
    trap 'rm -f "$tmp/uv.zip" "$tmp/uv"; rmdir "$tmp"' EXIT
    curl -fsSL --retry 2 --proto '=https' --proto-redir '=https' "$url" -o "$tmp/uv.zip"
    if command -v sha256sum >/dev/null; then actual=$(sha256sum "$tmp/uv.zip"); else actual=$(shasum -a 256 "$tmp/uv.zip"); fi
    [ "${actual%% *}" = "$expected" ] || { echo 'uv checksum failed' >&2; exit 1; }
    unzip -p "$tmp/uv.zip" '*/scripts/uv' > "$tmp/uv"
    chmod 700 "$tmp/uv"
    mv "$tmp/uv" "$tool"
    rm -f "$tmp/uv.zip"; rmdir "$tmp"; trap - EXIT
  fi
fi
export LECTURE_UV="$tool"
if [ "${1:-}" = --uv-path ]; then echo "$tool"; exit 0; fi
case "$1" in pipeline.py|listen.py|report.py|plan.py|export.py|align.py|render.py|transcribe.py|framing.py|runtime.py) script=$1; shift ;; *) exit 2 ;; esac
exec "$tool" run --no-project --no-config --python 3.11 python -B "$here/$script" "$@"
