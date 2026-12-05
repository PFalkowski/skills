## Addendum: script behaviour (not part of the reference file; used only to check answer keys)

- A review finding that blocks merge (a blocker, a major, or a breach of less-is-more or no-comment) is refuted by three refuters. A minor or a nit finding is refuted by one. The majority rule scales to the number of refuters used.
- The script has one more argument, `sliceReview`: `full` (the default, per-slice review runs as before), `blockers-only` (per-slice reviewers report only blocking findings; the others are dropped before refuting) and `off` (no per-slice review). Any other value throws.
- It exists so a conductor that will review the whole pull request before merge can turn the per-slice review down. With no whole-pull-request review to follow, `off` leaves the change with no agent review before merge, so it is never right there. When the owner wants every finding, nits included, from the per-slice review, `full` is right.
