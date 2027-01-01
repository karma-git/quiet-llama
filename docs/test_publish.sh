#!/usr/bin/env bash
# Exercise the exact publication command. Only local Git transports are allowed.
set -euo pipefail

temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
export GIT_CONFIG_GLOBAL="$temp/gitconfig" GIT_CONFIG_NOSYSTEM=1 GIT_ALLOW_PROTOCOL=file
export GIT_AUTHOR_NAME=fixture GIT_AUTHOR_EMAIL=test@example.org
export GIT_COMMITTER_NAME=fixture GIT_COMMITTER_EMAIL=test@example.org
export GITHUB_REPOSITORY=karma-git/quiet-llama GITHUB_REF=refs/heads/main
export GITHUB_STEP_SUMMARY="$temp/summary"
unset GH_TOKEN GITHUB_TOKEN

git config --file "$GIT_CONFIG_GLOBAL" url."file://$temp/origin".insteadOf "https://github.com/$GITHUB_REPOSITORY"
git init -q -b main "$temp/origin.git"
git -C "$temp/origin.git" commit -q --allow-empty -m 'Fixture source'
GITHUB_SHA=$(git -C "$temp/origin.git" rev-parse HEAD)
export GITHUB_SHA

wiki="$temp/origin.wiki.git"
git init -q --bare -b master "$wiki"
git init -q -b master "$temp/seed"
echo 'Quiet Llama' > "$temp/seed/Home.md"
echo 'Local notes' > "$temp/seed/Other.md"
# A previous build may have published the same guide under an older name.
python3 -B docs/wiki.py --output "$temp/old"
cp "$temp/old/Users.md" "$temp/seed/Old-Users.md"
git -C "$temp/seed" add -A
git -C "$temp/seed" commit -qm 'Initial Home'
git -C "$temp/seed" push -q "$wiki" HEAD

sync_wiki() {
  local runner
  runner=$(mktemp -d "$temp/run.XXXXXX")
  RUNNER_TEMP="$runner" bash docs/publish.sh
}

commits() {
  git -C "$wiki" rev-list --count HEAD
}

GITHUB_SHA=outdated sync_wiki
test "$(commits)" = 1
sync_wiki
test "$(commits)" = 2
sync_wiki
test "$(commits)" = 2

git clone -q "$wiki" "$temp/check"
grep -Fxq 'Local notes' "$temp/check/Other.md"
grep -Fq 'wiki/Users' "$temp/check/Home.md"
test -f "$temp/check/_Sidebar.md"
test -f "$temp/check/Users.md"
test ! -e "$temp/check/Old-Users.md"
python3 -B docs/wiki.py --output "$temp/check"
test -z "$(git -C "$temp/check" status --porcelain)"

echo 'Manual change' >> "$temp/check/Users.md"
git -C "$temp/check" commit -qam 'Manual edit'
git -C "$temp/check" push -q origin HEAD
if sync_wiki > "$temp/conflict.log" 2>&1; then
  echo 'Expected a manual edit to block publication.' >&2
  exit 1
fi
grep -Fq 'Unmanaged or edited page Users.md' "$temp/conflict.log"
test "$(commits)" = 3
echo 'Verified Git publication, stale builds, idempotency and manual edits.'
