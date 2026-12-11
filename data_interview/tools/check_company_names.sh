#!/usr/bin/env bash
# Fail if any file under the given paths contains a blocked company name.
# Always blocks the placeholder "xyzxyz" (used in the source groups instead of the real name), so it
# never reaches finished content. Real names can be added, one per line, in a file kept OUTSIDE the
# repo: ~/.config/company_names.txt (or set COMPANY_NAMES_FILE).
# Usage: tools/check_company_names.sh <path>...   exit 1 if any hit.
list="${COMPANY_NAMES_FILE:-$HOME/.config/company_names.txt}"
pats=(-e xyzxyz)
[ -s "$list" ] && pats+=(-f "$list")
if grep -rniI "${pats[@]}" "$@"; then echo "COMPANY NAME FOUND"; exit 1; fi
echo "no company names"
