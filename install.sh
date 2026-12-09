#!/usr/bin/env bash
set -euo pipefail

# Unified installer for the 5-skill dstack Creative Suite monorepo.
# Usage:
#   ./install.sh                            # Installs all 5 skills to ~/.gemini/skills (Antigravity)
#   ./install.sh --target claude            # Installs to ~/.claude/skills
#   ./install.sh --target cursor            # Installs to ~/.cursor/skills
#   ./install.sh --target codex             # Installs to ~/.codex/skills
#   ./install.sh --target /custom/dir       # Installs to a custom directory
#   ./install.sh --with-runtime             # Also installs offline JS libraries to ~/.cache/dstack-runtime
#   ./install.sh --only dstack,visual-essay # Installs a comma-separated subset

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_SRC="${REPO_ROOT}/skills"
ALL_SKILLS=(
  "dstack"
  "visual-essay-studio"
  "visual-essay"
  "essay-gemini-art-director"
  "essay-tactic-composer"
)

TARGET_SPEC="antigravity"
WITH_RUNTIME=0
ONLY_CSV=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target|-t)
      TARGET_SPEC="${2:?Missing value for --target}"
      shift 2
      ;;
    --only)
      ONLY_CSV="${2:?Missing value for --only}"
      shift 2
      ;;
    --with-runtime)
      WITH_RUNTIME=1
      shift
      ;;
    -h|--help)
      sed -n '3,11p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      exit 2
      ;;
  esac
done

case "${TARGET_SPEC}" in
  antigravity) DEST_ROOT="${HOME}/.gemini/skills" ;;
  claude)      DEST_ROOT="${HOME}/.claude/skills" ;;
  cursor)      DEST_ROOT="${HOME}/.cursor/skills" ;;
  codex)       DEST_ROOT="${HOME}/.codex/skills" ;;
  *)           DEST_ROOT="${TARGET_SPEC}" ;;
esac

if [[ -n "${ONLY_CSV}" ]]; then
  IFS=',' read -r -a SELECTED_SKILLS <<< "${ONLY_CSV}"
else
  SELECTED_SKILLS=("${ALL_SKILLS[@]}")
fi

mkdir -p "${DEST_ROOT}"

for skill in "${SELECTED_SKILLS[@]}"; do
  skill="$(echo "${skill}" | xargs)"
  if [[ ! -d "${SKILLS_SRC}/${skill}" ]]; then
    echo "Error: skill '${skill}' not found under ${SKILLS_SRC}" >&2
    exit 1
  fi
  rm -rf "${DEST_ROOT:?}/${skill}"
  cp -a "${SKILLS_SRC}/${skill}" "${DEST_ROOT}/${skill}"
  find "${DEST_ROOT}/${skill}" \( -name '__pycache__' -o -name 'node_modules' \) -exec rm -rf {} + 2>/dev/null || true
  echo "Installed ${skill} -> ${DEST_ROOT}/${skill}"
done

if [[ "${WITH_RUNTIME}" -eq 1 ]]; then
  CACHE_DIR="${HOME}/.cache/dstack-runtime"
  mkdir -p "${CACHE_DIR}"
  cp "${SKILLS_SRC}/dstack/runtime/package.json" "${SKILLS_SRC}/dstack/runtime/package-lock.json" "${CACHE_DIR}/"
  npm --prefix "${CACHE_DIR}" ci
  echo "Installed offline JS runtime -> ${CACHE_DIR}"
fi

echo ""
echo "Done! Installed ${#SELECTED_SKILLS[@]} skill(s) into ${DEST_ROOT}."
echo "Run tests: python3 -B -m unittest discover -s \"${DEST_ROOT}/dstack/tests\" -v"
