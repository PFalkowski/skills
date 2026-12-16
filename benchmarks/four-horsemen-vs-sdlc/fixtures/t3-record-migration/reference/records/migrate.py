import copy


class MigrationError(ValueError):
    pass


_V1_KEYS = {"version", "name", "email", "phone", "tags"}


def _split_tags(raw):
    seen = []
    for piece in (raw or "").split(","):
        piece = piece.strip()
        if piece and piece not in seen:
            seen.append(piece)
    return seen


def migrate(record):
    version = record.get("version", 1)
    if version == 2 and type(version) is int:
        return copy.deepcopy(record)
    if version != 1 or type(version) is not int:
        raise MigrationError(f"unsupported version: {version!r}")
    if "email" not in record:
        raise MigrationError("version 1 record is missing required field: email")
    given, _, family = record["name"].rpartition(" ")
    if not given:
        given, family = family, ""
    result = {
        "version": 2,
        "given_name": given,
        "family_name": family,
        "contacts": {"email": record["email"], "phone": record.get("phone")},
        "tags": _split_tags(record.get("tags")),
    }
    for key, value in record.items():
        if key not in _V1_KEYS:
            result[key] = copy.deepcopy(value)
    return result
