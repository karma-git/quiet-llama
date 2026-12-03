#!/usr/bin/env bash
set -euo pipefail

site="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
quartz="$site/.quartz"
version=4.5.2

python3 "$site/scripts/prepare_content.py"
if [[ ! -d "$quartz/.git" ]]; then
  git clone --quiet --depth 1 --branch "v$version" https://github.com/jackyzha0/quartz.git "$quartz"
fi
cd "$quartz"
git checkout --quiet --detach "v$version"
cp "$site/quartz.config.ts" "$site/quartz.layout.ts" .
npm ci --no-audit --no-fund
node quartz/bootstrap-cli.mjs build --directory "$site/.content" --output "$site/public"
python3 "$site/scripts/check_output.py"
