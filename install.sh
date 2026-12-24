#!/usr/bin/env bash
[ -n "${BASH_VERSION:-}" ] || exec bash "$0" "$@" # when it was started with "sh install.sh"
set -euo pipefail

unset CDPATH
repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# The installer and the dstack commands need Python 3.12 or newer. macOS often has an older python3.
found=""
for name in python3 $(compgen -c python3. | grep -xE 'python3\.[0-9]+' | sort -u -t. -k2n); do
  version="$("$name" -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null)" || continue
  if [[ $version == 3.* ]] && ((${version#3.} >= 12)); then
    DSTACK_PYTHON="$name" exec "$name" -B "${repo_root}/scripts/install_skills.py" "$@"
  fi
  found+="${found:+, }${name} is Python ${version}"
done
echo "dstack needs Python 3.12 or newer. Found: ${found:-no python3}." >&2
echo "Get it from https://www.python.org/downloads/ or your package manager, then run this again." >&2
exit 2
