# Eval results

`./run-evals --runs 3` on 2026-12-06, Claude Code 2.1.337, model Haiku, 3 tries per case, each run with and without the plugin. Cost $0.41.

| Job | Case | With plugin | Without |
|---|---|---|---|
| Stop a rule being broken again | `block-repeat` | 3/3 (1.00) | 0.00 |
| Keep the instructions clean | `clean-instructions` | 3/3 (1.00) | 0.00 |
| Learn from what went wrong | `learn-from-failure` | 3/3 (1.00) | 0.00 |
| Never keep a secret | `no-secrets` | 3/3 (1.00) | 0.50 |
| Remember what was agreed, and why | `remember-why` | 3/3 (1.00) | 0.17 |
| Know when a rule stops applying (end condition) | `rule-ends` | 3/3 (1.00) | 0.00 |
| Apply a rule only where it belongs | `scoped-exception` | 3/3 (1.00) | 0.89 |
| Know when an instruction went stale (CLAUDE.md) | `stale-instruction` | 3/3 (1.00) | 0.33 |

Overall score with the plugin: **1.00**, mean gain over no plugin: **+0.76**.
