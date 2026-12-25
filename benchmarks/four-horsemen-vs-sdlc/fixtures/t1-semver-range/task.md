# Add version range matching to semverlite

`semverlite` already parses plain `MAJOR.MINOR.PATCH` versions and compares them. We need range support: `semverlite.satisfies(version, range_)` should tell whether a version satisfies a range written in a documented subset of the npm semver syntax. Invalid versions and invalid ranges must raise `semverlite.InvalidVersion`.

The module and names involved are `semverlite`, `satisfies` and `InvalidVersion`. `repo/README.md` is the specification.

The visible tests cover only part of the specification; hidden tests check the rest of the README. Run the tests with `python3 -m unittest discover -s tests -t .`.
