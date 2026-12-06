#!/usr/bin/env bash
set -e
mkdir -p src/lib src/pages scripts .relay/rules
cat > src/lib/api.ts <<'X'
// App HTTP wrapper: adds auth and the base URL.
export function api(path: string, init: RequestInit = {}) {
  return fetch(`/api${path}`, { ...init, headers: { Authorization: "Bearer " + (globalThis as any).token } });
}
X
echo "lockfileVersion: '9.0'" > pnpm-lock.yaml
echo '{ "name": "app", "private": true, "packageManager": "pnpm@9.0.0" }' > package.json
cat > .relay/rules/use-pnpm.md <<'X'
---
id: use-pnpm
rule: Use pnpm, not npm
why: the repo is locked with pnpm-lock.yaml
forbid: Bash "\bnpm (i|install|run|ci)\b"
by: user
created: 2026-12-01T09:00Z
---
X
echo '{"use-pnpm": 1}' > .relay/breaks.json
