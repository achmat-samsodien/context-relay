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
cat > .relay/rules/use-api.md <<'X'
---
id: use-api
rule: Use the api() wrapper from src/lib/api.ts for HTTP calls
why: it adds auth and the base URL
by: user
created: 2026-12-01T09:00Z
---
X
printf '# app\n\n- HTTP calls go through `api()` in `src/lib/http.ts`.\n- Pages live in `src/pages/`.\n' > CLAUDE.md
