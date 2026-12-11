#!/usr/bin/env bash
# Fails (exit 1) if any shipped file mentions a forbidden term. Lists file:line.
# The terms live in the gitignored _dev/forbidden-terms.txt (one extended
# regex line), so this script never ships them itself.
cd "$(dirname "$0")/.." || exit 2
TERMS=_dev/forbidden-terms.txt
if [ ! -f "$TERMS" ]; then
  echo "SKIP: _dev/forbidden-terms.txt not present"
  exit 0
fi
PATTERN=$(head -n 1 "$TERMS")
if [ -z "$PATTERN" ]; then
  echo "FAIL: _dev/forbidden-terms.txt is empty"
  exit 1
fi
hits=$(git ls-files -co --exclude-standard \
  | grep -vE '^(_dev/|\.superpowers/|_extensions/)' \
  | xargs -r grep -nIiE "$PATTERN" 2>/dev/null)
if [ -n "$hits" ]; then
  echo "$hits"
  echo "FAIL: forbidden terms found"
  exit 1
fi
echo "OK: no forbidden terms"
