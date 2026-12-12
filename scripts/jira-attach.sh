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

# Required positional arguments: <ISSUE_KEY> <FILENAME.png>
ISSUE_KEY="${1:?Usage: $0 <ISSUE_KEY> <FILENAME.png>}"
FILE_NAME="${2:?Usage: $0 <ISSUE_KEY> <FILENAME.png>}"

# Build full path from ~/Downloads and confirm the file exists
FILE_PATH="$HOME/Downloads/$FILE_NAME"

if [[ ! -f "$FILE_PATH" ]]; then
  echo "Error: File not found at $FILE_PATH" >&2
  exit 1
fi

echo "All required values are set and '$FILE_PATH' exists."

curl --fail-with-body --silent --show-error \
  --location --request POST "https://${JIRA_DOMAIN}.atlassian.net/rest/api/3/issue/${ISSUE_KEY}/attachments" \
  -u "${JIRA_EMAIL}:${JIRA_API_TOKEN}" \
  -H "X-Atlassian-Token: no-check" \
  --form "file=@\"${FILE_PATH}\"" \
  > /dev/null

echo -e "\nUploaded ${FILE_PATH} to ${ISSUE_KEY}."
