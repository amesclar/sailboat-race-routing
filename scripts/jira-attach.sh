#!/usr/bin/env bash
set -euo pipefail

# Required environment variables (set and export these in ~/.zshrc)
: "${JIRA_DOMAIN:?Set JIRA_DOMAIN in ~/.zshrc (e.g., your-site.atlassian.net)}"
: "${JIRA_EMAIL:?Set JIRA_EMAIL in ~/.zshrc}"
: "${JIRA_API_TOKEN:?Set JIRA_API_TOKEN in ~/.zshrc}"

# Strip scheme, trailing slash, and any existing .atlassian.net suffix
JIRA_DOMAIN="${JIRA_DOMAIN#https://}"
JIRA_DOMAIN="${JIRA_DOMAIN#http://}"
JIRA_DOMAIN="${JIRA_DOMAIN%/}"
JIRA_DOMAIN="${JIRA_DOMAIN%.atlassian.net}"

USAGE="Usage: $0 <ISSUE_KEY> <FILENAME.png> [<FILENAME.png> ...]"

# Required positional arguments: <ISSUE_KEY> then one or more file names.
# File names may be separate arguments or a comma-separated list with spaces.
ISSUE_KEY="${1:?$USAGE}"
shift

FILES=()
for argument in "$@"; do
  IFS=',' read -r -a parts <<< "$argument"
  for part in "${parts[@]}"; do
    part="${part#"${part%%[![:space:]]*}"}"
    part="${part%"${part##*[![:space:]]}"}"
    if [[ -n "$part" ]]; then
      FILES+=("$part")
    fi
  done
done

if [[ ${#FILES[@]} -eq 0 ]]; then
  echo "$USAGE" >&2
  exit 1
fi

# Confirm every file exists in ~/Downloads before uploading any of them
PATHS=()
for FILE_NAME in "${FILES[@]}"; do
  FILE_PATH="$HOME/Downloads/$FILE_NAME"
  if [[ ! -f "$FILE_PATH" ]]; then
    echo "Error: File not found at $FILE_PATH" >&2
    exit 1
  fi
  PATHS+=("$FILE_PATH")
done

for FILE_PATH in "${PATHS[@]}"; do
  echo "All required values are set and '$FILE_PATH' exists."
done

for FILE_PATH in "${PATHS[@]}"; do
  curl --fail-with-body --silent --show-error \
    --location --request POST "https://${JIRA_DOMAIN}.atlassian.net/rest/api/3/issue/${ISSUE_KEY}/attachments" \
    -u "${JIRA_EMAIL}:${JIRA_API_TOKEN}" \
    -H "X-Atlassian-Token: no-check" \
    --form "file=@\"${FILE_PATH}\"" \
    > /dev/null

  echo "Uploaded ${FILE_PATH} to ${ISSUE_KEY}."
done
