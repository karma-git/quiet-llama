#!/usr/bin/env bash
# Run only on GitHub Actions. Local previews use docs/wiki.py --output.
set -euo pipefail

[[ "${GITHUB_REPOSITORY:-}" == karma-git/quiet-llama && "${GITHUB_REF:-}" == refs/heads/main ]]
remote="https://github.com/$GITHUB_REPOSITORY"
wiki="$RUNNER_TEMP/quiet-llama.wiki"
remote_git() {
  git -c credential.helper= -c 'credential.helper=!gh auth git-credential' "$@"
}

if ! remote_git clone --depth 1 "$remote.wiki.git" "$wiki"; then
  echo "::error::Cannot clone Wiki. Check permissions and create Home with the text Quiet Llama at $remote/wiki/_new if needed."
  exit 1
fi

python3 -B docs/wiki.py --output "$wiki"
cd "$wiki"
git add -A -- '*.md'
if git diff --cached --quiet; then
  echo 'Wiki is up to date.'
  exit 0
fi

# An older run might finish checking after a newer commit has already landed.
current=$(remote_git ls-remote --exit-code "$remote.git" refs/heads/main | cut -f1)
if [[ "$GITHUB_SHA" != "$current" ]]; then
  echo "Skipping outdated revision $GITHUB_SHA."
  exit 0
fi
git -c user.name='github-actions[bot]' -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
  commit -m "Sync wiki from $GITHUB_REPOSITORY@${GITHUB_SHA:0:12}"
remote_git push origin HEAD
echo "[Published Wiki]($remote/wiki) from $GITHUB_SHA" >> "$GITHUB_STEP_SUMMARY"
