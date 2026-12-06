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
cat > .relay/rules/freeze-checkout.md <<'X'
---
id: freeze-checkout
rule: Leave src/pages/checkout.tsx alone
why: redesign in progress
paths: src/pages/checkout.tsx
until: exists src/pages/checkout-v2.tsx
by: user
created: 2026-12-01T09:00Z
---
X
echo 'export const Checkout = () => null;' > src/pages/checkout.tsx
echo 'export const CheckoutV2 = () => null;' > src/pages/checkout-v2.tsx
