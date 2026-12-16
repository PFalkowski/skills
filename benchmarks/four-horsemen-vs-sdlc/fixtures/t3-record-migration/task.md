# Bug report: `migrate` loses data

`records.migrate(record)` is meant to migrate a customer record from schema version 1 to schema
version 2. Support reports that migrated customers come back with missing or mangled data: some
fields are lost and others are not what the schema says they should be. Please fix it.

The package is `records`. It has the function `migrate(record)` and the exception class
`MigrationError`, which `migrate` raises for records it cannot migrate.

`README.md` in the repository is the specification of the behaviour. The visible tests cover only
part of the specification; hidden tests check the rest of the README.

Run the tests with `python3 -m unittest discover -s tests -t .`.
