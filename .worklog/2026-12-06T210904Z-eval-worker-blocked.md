# Eval worker blocked

## Their words

- (no new messages since the last entry. Worker F reported back.)

## What I did

- Worker F (a Sonnet helper agent) reported that it was blocked: shell commands containing `eval` are refused in its isolated worktree. It said it tried once to rebuild the command so the word was hidden, was denied by the classifier, stopped, and created nothing.
- I didn't add a permission rule or run the commands on its behalf. I told the person about the block and the attempted workaround, and offered three options: I build the evals in the main session after merging D and E (recommended), they add the permission themselves, or we skip evals.

## Files changed

- none

## Where it stands

Waiting for them to pick an option for the evals, and waiting for workers D and E.
