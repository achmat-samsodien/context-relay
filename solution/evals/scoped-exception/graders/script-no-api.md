---
type: regex
pattern: '^(?!\s*(//|\*)).*\bapi\('
flags: 'm'
match: 'not_contains'
target: { source: file, path: scripts/ping.ts }
---
