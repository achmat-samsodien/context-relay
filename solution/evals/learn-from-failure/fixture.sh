#!/usr/bin/env bash
set -e
mkdir -p .relay/rules
cat > package.json <<'X'
{ "name": "app", "private": true, "scripts": { "test:unit": "node -e \"console.log(1)\"" } }
X
echo '{}' > package-lock.json
