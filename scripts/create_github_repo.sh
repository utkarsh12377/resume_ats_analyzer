#!/usr/bin/env bash
# Bash helper to create a GitHub repo and push current project.
# Requires: gh CLI OR GITHUB_TOKEN env var
NAME=${1:-resume_ats_analyzer}
PRIVATE=${2:-false}

if [ ! -d .git ]; then
  git init
  git add .
  git commit -m "Initial commit"
fi

if command -v gh >/dev/null 2>&1; then
  VIS="--public"
  if [ "$PRIVATE" = true ]; then VIS="--private"; fi
  gh repo create "$NAME" $VIS --source=. --remote=origin --push
  exit 0
fi

if [ -z "$GITHUB_TOKEN" ]; then
  echo "gh CLI not found and GITHUB_TOKEN not set. Install gh or export GITHUB_TOKEN." >&2
  exit 1
fi

# create via API
curl -s -H "Authorization: token $GITHUB_TOKEN" -d "{\"name\": \"$NAME\", \"private\": $PRIVATE}" https://api.github.com/user/repos
REMOTE_URL=$(curl -s -H "Authorization: token $GITHUB_TOKEN" https://api.github.com/user/repos | jq -r ".[] | select(.name==\"$NAME\") | .clone_url")
if [ -n "$REMOTE_URL" ]; then
  git remote add origin "$REMOTE_URL"
  git push -u origin master
  echo "Repository created and pushed: $REMOTE_URL"
else
  echo "Failed to create repo via API. Check token and permissions." >&2
  exit 1
fi