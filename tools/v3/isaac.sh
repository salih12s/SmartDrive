#!/usr/bin/env bash
# Run from the repository root in WSL, using the same Windows install as V1.
set -eo pipefail
out=${1:?usage: isaac.sh output-directory --jobs N or --serve}
shift
mkdir -p "$out"
if [[ -e $out/events.jsonl || -e $out/summary.json || -e $out/status.json ]]; then
    echo "Use a new output directory for each session." >&2
    exit 2
fi
case "${1-}" in
    --serve) mode=(-Serve) ;;
    --jobs) mode=(-Jobs "${2:?supply a job count}") ;;
    *) echo 'Expected --serve or --jobs N' >&2; exit 2 ;;
esac
exec powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$(wslpath -w "$PWD/tools/v3/isaac.ps1")" \
     -OutputPath "$(wslpath -w "$(realpath "$out")")" "${mode[@]}"
