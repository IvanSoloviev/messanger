#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <github_repo_url> [branch]"
  echo "Example: $0 git@github.com:you/messanger.git work"
  exit 1
fi

REPO_URL="$1"
BRANCH="${2:-work}"

if git remote get-url origin >/dev/null 2>&1; then
  echo "origin already exists: $(git remote get-url origin)"
  echo "Updating origin URL to: ${REPO_URL}"
  git remote set-url origin "${REPO_URL}"
else
  echo "Adding origin: ${REPO_URL}"
  git remote add origin "${REPO_URL}"
fi

echo "Pushing branch '${BRANCH}' to GitHub..."
git push -u origin "${BRANCH}"

echo
echo "Done. Your branch is now on GitHub."
