class MigrationError(ValueError):
    pass


def migrate(record):
    given, _, family = record["name"].partition(" ")
    return {
        "version": 2,
        "given_name": given,
        "family_name": family,
        "contacts": {"email": record["email"], "phone": record.get("phone")},
        "tags": record.get("tags", "").split(","),
    }
