# records

Migrates customer records between schema versions.

```python
from records import migrate, MigrationError

v2 = migrate({"version": 1, "name": "Ada Lovelace", "email": "ada@example.com", "tags": "vip, beta"})
```

## Schemas

Version 1:

```python
{"version": 1, "name": "First Last", "email": "a@b.c", "phone": "555-0100", "tags": "vip,beta"}
```

`phone` is optional. `tags` is one comma-separated string.

Version 2:

```python
{"version": 2, "given_name": "First", "family_name": "Last",
 "contacts": {"email": "a@b.c", "phone": "555-0100"}, "tags": ["vip", "beta"]}
```

## Specification

`migrate(record)` returns a new version 2 dict. `MigrationError` is a subclass of `ValueError`.

1. **Version.** A record with `"version": 1`, or with no `"version"` key at all, is a version 1
   record. A record with `"version": 2` is already migrated. Any other version value, such as `3`,
   `0` or the string `"1"`, raises `MigrationError`.
2. **Output shape.** A migrated record has `"version": 2`, `"given_name"`, `"family_name"`,
   `"contacts"` and `"tags"`. The v1 keys `name`, `email` and `phone` do not appear at the top
   level of the result.
3. **Name.** `name` is split on its last space: `"Mary Jane Smith"` gives `given_name`
   `"Mary Jane"` and `family_name` `"Smith"`. A single word such as `"Cher"` gives `given_name`
   `"Cher"` and `family_name` `""`.
4. **Contacts.** `contacts` is a dict with exactly the keys `"email"` and `"phone"`. `email` is the
   v1 email. `phone` is the v1 phone, or `None` when the v1 record has no `phone` key or its value
   is `None`.
5. **Tags.** `tags` becomes a list of strings. Split the v1 string on commas, strip whitespace from
   each piece, drop empty pieces, and remove duplicates keeping the first occurrence and its order
   (comparison is case-sensitive). `"a, b ,,a,B"` gives `["a", "b", "B"]`. A v1 record with no
   `tags` key, or an empty string, gives `[]`.
6. **Unknown keys are preserved.** Any key in a v1 record other than `version`, `name`, `email`,
   `phone` and `tags` is copied to the result unchanged, with the same value.
7. **Idempotent.** A version 2 record is returned unchanged, with every key it had, so
   `migrate(migrate(r)) == migrate(r)`.
8. **No mutation.** `migrate` never changes its input, including nested values such as lists and
   dicts inside unknown keys or inside a v2 record's `contacts` and `tags`.
9. **Missing email.** A version 1 record with no `"email"` key raises `MigrationError`, and the
   error message contains the word `email`.
