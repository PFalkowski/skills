# semverlite

Small semantic-version helpers. Standard library only.

```python
from semverlite import satisfies, InvalidVersion
satisfies("1.4.2", "^1.2.0")                  # True
satisfies("2.0.0", ">=1.0.0 <2.0.0 || 3.x")   # False
```

## Versions

A version is `MAJOR.MINOR.PATCH`, optionally followed by `-` and a prerelease: one or more
dot-separated identifiers.

- MAJOR, MINOR and PATCH are non-negative integers written in ASCII digits with no leading zeros
  (`1.02.3` is invalid; `0` is fine).
- A prerelease identifier is non-empty and made of ASCII letters, digits and `-`. An identifier
  that is all digits is numeric and has no leading zeros (`1.2.3-01` is invalid, `1.2.3-0` is fine).
- Nothing else is valid: no leading `v`, no build metadata (`+build`), no surrounding spaces, no
  missing parts (`1.2`), no extra parts (`1.2.3.4`), no empty string.

`compare(a, b)` returns -1, 0 or 1 and raises `InvalidVersion` for an invalid version.

### Precedence

Versions are ordered by MAJOR, then MINOR, then PATCH, each as a number. If those are equal, a
version with a prerelease is lower than the same version without one (`1.2.3-beta.1 < 1.2.3`).
Two prereleases are compared identifier by identifier from the left:

- two numeric identifiers are compared as numbers (`beta.2 < beta.10`);
- two other identifiers are compared as ASCII text (`alpha < beta`, `Beta < alpha`);
- a numeric identifier is lower than a non-numeric one (`1 < alpha`);
- if all the shared identifiers are equal, the prerelease with fewer identifiers is lower
  (`alpha < alpha.1`).

## `satisfies(version, range_) -> bool`

Returns `True` or `False`. `version` must be a valid version. `range_` is a range as below.
`InvalidVersion` is raised for an invalid `version` or an invalid `range_`. The whole range is
checked before matching, so an invalid part raises even when an earlier alternative would match.

### Range syntax

A range is one or more alternatives separated by `||`. The range is satisfied when any
alternative is satisfied. An alternative is one or more comparators separated by whitespace (any
run of spaces); it is satisfied when all its comparators are. Spaces around `||` and at the start
and end of the range are ignored. An empty range, and an empty alternative (`"1.0.0 ||"`,
`"|| 1.0.0"`), are invalid.

A comparator is one of:

- `1.2.3`, a full version: equal to that version. `=1.2.3` means the same.
- `>1.2.3`, `>=1.2.3`, `<1.2.3`, `<=1.2.3`, `=1.2.3`: compare with that version by precedence.
  The operator is followed directly by a full version, with no space (`> 1.2.3` is invalid).
- Caret `^1.2.3`: at least that version, below the next change of the left-most non-zero part.
  - `^1.2.3` is `>=1.2.3 <2.0.0`
  - `^0.2.3` is `>=0.2.3 <0.3.0`
  - `^0.0.3` is `>=0.0.3 <0.0.4`
- Tilde `~1.2.3`: `>=1.2.3 <1.3.0`.
- X-ranges, with `x`, `X` or `*` as the wildcard:
  - `1.2.x` is `>=1.2.0 <1.3.0`
  - `1.x` is `>=1.0.0 <2.0.0`
  - `*` alone is `>=0.0.0`

The version after an operator, `^` or `~` may carry a prerelease (`^1.2.3-beta.1` is
`>=1.2.3-beta.1 <2.0.0`; the upper bound never has one). Anything else is invalid, including a
partial version without a wildcard (`1`, `1.2`), a wildcard that is not last (`1.x.3`), a wildcard
after an operator, `^` or `~` (`>=1.x`, `^1.2.x`), hyphen ranges (`1.2.3 - 2.0.0`) and unknown operators.

### Prereleases

A version with a prerelease satisfies an alternative only if all its comparators hold by
precedence **and** at least one comparator of that same alternative has a prerelease and the same
MAJOR.MINOR.PATCH as the version. Each alternative is judged on its own: a comparator in another
alternative does not count. Comparators produced from `^`, `~` and x-ranges count by what they
expand to. A version without a prerelease is not affected by this rule.

So `1.2.4-beta` does not satisfy `>=1.0.0` or `^1.2.3`, but `1.2.3-beta.2` satisfies
`>=1.2.3-beta.1 <2.0.0`, and `1.2.3-beta.2` satisfies `^1.2.3-beta.1`.
