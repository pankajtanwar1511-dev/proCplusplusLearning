#!/usr/bin/env bash
# Grep files/dirs for company names. The names live in the git-ignored file
# data_interview/raw/company_names.txt (one per line), so they never enter the repo.
# Usage: tools/check_company_names.sh <path>...   exit 1 if any hit.
here="$(cd "$(dirname "$0")/.." && pwd)"
list="$here/raw/company_names.txt"
[ -s "$list" ] || { echo "missing $list (one company name per line)"; exit 2; }
if grep -rniIF -f "$list" "$@"; then echo "COMPANY NAME FOUND"; exit 1; fi
echo "no company names"
