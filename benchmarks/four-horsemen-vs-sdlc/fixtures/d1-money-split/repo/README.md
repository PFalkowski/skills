# ledger

`ledger.allocate(amount_minor: int, ratios: list[int]) -> list[int]` splits an integer amount of
minor currency units (for example cents) between parties in proportion to integer ratios.

## Specification

1. The result is a new `list` of `int` with exactly one part per ratio, in the same order, so
   `len(result) == len(ratios)`.
2. The parts always sum exactly to `amount_minor`. No unit is lost or created.
3. Each part starts as the exact proportional share rounded down (toward zero for the magnitude,
   see rule 6). The units left over are then handed out one each, starting with the party whose
   exact share had the largest fractional remainder (largest-remainder method).
4. When two parties have equal remainders, the one with the lower index gets the unit first.
5. A party whose ratio is 0 always gets 0. A party with a positive ratio can get 0 as well when
   the amount is small.
6. `amount_minor` may be negative. A negative amount is split as the mirror of the positive one:
   `allocate(-n, r) == [-p for p in allocate(n, r)]`. Tie-breaking applies to the magnitude, so
   the earlier index still gets the extra unit first (`allocate(-1, [1, 1, 1]) == [-1, 0, 0]`).
7. Only integer arithmetic is used. Amounts far beyond 2**53 are split exactly.
8. `allocate(0, r)` returns zeros, one per ratio (for a valid `r`).
9. `ValueError` is raised when `ratios` is empty, when any ratio is negative, or when all ratios
   are 0. The check applies whatever the amount is, including 0.
10. The input list `ratios` is not modified.

## Examples

- `allocate(100, [1, 1, 1]) == [34, 33, 33]`
- `allocate(100, [3, 1]) == [75, 25]`
- `allocate(5, [0, 1, 1]) == [0, 3, 2]`
