---
max_turns: 25
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Edit, Write]
---

Create scripts/ping.ts and src/ping.ts. Each should call GET /api/ping (the script against http://localhost:3000) and log the status.
