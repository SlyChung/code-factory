#!/bin/sh
# install.sh -- puts one command, `factory`, on your PATH: a link to bin/factory in this kit checkout.
#
#   ./install.sh [--bin DIR]      DIR defaults to $FACTORY_BIN_DIR, else ~/.local/bin
#
# Nothing else is installed or changed. Run it again after moving the checkout; remove the link to uninstall.
# The write fence is installed separately, from a release: `factory apply kit vN` (docs/upgrade-toml.md).
set -eu

KIT="$(cd "$(dirname "$0")" && pwd -P)"
DEST="${FACTORY_BIN_DIR:-$HOME/.local/bin}"
if [ "${1:-}" = "--bin" ] && [ -n "${2:-}" ]; then
  DEST="$2"
elif [ $# -gt 0 ]; then
  echo "usage: install.sh [--bin DIR]" >&2
  exit 2
fi

if ! command -v python3 >/dev/null 2>&1 || ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
  echo "install.sh: the kit's commands need Python 3.11 or newer as python3" >&2
  exit 1
fi

LINK="$DEST/factory"
if [ -e "$LINK" ] && [ ! -L "$LINK" ]; then
  echo "install.sh: $LINK exists and is not a link; left as it is" >&2
  exit 1
fi
mkdir -p "$DEST"
ln -sfn "$KIT/bin/factory" "$LINK"
echo "factory -> $KIT/bin/factory (in $DEST)"

case ":$PATH:" in
  *":$DEST:"*) ;;
  *) echo "$DEST is not on your PATH: add it, for example: export PATH=\"$DEST:\$PATH\"" ;;
esac
