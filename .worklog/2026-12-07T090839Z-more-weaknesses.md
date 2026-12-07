## Their words
any other shortcomings or weaknesses?

## What I did
I listed the remaining weaknesses in chat. I checked one in the code (guard.freeze_forbid): a freeze only blocks Edit, Write, MultiEdit and NotebookEdit, so a Bash command such as `sed -i` or `echo >` on a frozen file is not blocked, and a freeze on a glob (src/**) is not made automatic. Everything else I listed is from what I tested or did not test. I changed no files.

## Files changed
none

## Where it stands
Waiting on the user: which of these to fix before submitting, or record the demo.
