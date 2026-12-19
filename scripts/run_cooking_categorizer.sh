#!/usr/bin/env bash
set -euo pipefail

show_usage() {
  cat <<'USAGE'
Usage:
  scripts/run_cooking_categorizer.sh PLAYLIST_URL_OR_ID [options]

Options are passed through to scripts.categorize_playlist:
  --apply
  --limit N
  --privacy-status private|unlisted|public
  --translate-api-key KEY
  --output PATH
  --markdown-output PATH

You can also set COOKING_PLAYLIST instead of passing PLAYLIST_URL_OR_ID.

Examples:
  scripts/run_cooking_categorizer.sh "https://www.youtube.com/playlist?list=..."
  scripts/run_cooking_categorizer.sh "$COOKING_PLAYLIST" --limit 20
  scripts/run_cooking_categorizer.sh "$COOKING_PLAYLIST" --apply
USAGE
}

resolve_project_dir() {
  local script_dir
  script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  cd "$script_dir/.." && pwd
}

resolve_python_bin() {
  if [[ -n "${PYENV:-}" && -x "$PYENV/bin/python3" ]]; then
    printf '%s\n' "$PYENV/bin/python3"
    return
  fi
  printf '%s\n' "${PYTHON:-python3}"
}

main() {
  if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
    show_usage
    return 0
  fi

  local playlist="${1:-${COOKING_PLAYLIST:-}}"
  if [[ -z "$playlist" ]]; then
    show_usage >&2
    return 2
  fi

  if [[ $# -gt 0 ]]; then
    shift
  fi

  local project_dir python_bin
  project_dir="$(resolve_project_dir)"
  python_bin="$(resolve_python_bin)"
  cd "$project_dir"

  "$python_bin" -m scripts.categorize_playlist --playlist "$playlist" "$@"
}

main "$@"
