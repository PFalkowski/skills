import posixpath


class UnsafePathError(ValueError):
    pass


def safe_join(root, user_path):
    if "\0" in user_path:
        raise UnsafePathError("NUL in path")
    path = user_path.replace("\\", "/")
    if not path:
        raise UnsafePathError("empty path")
    if path.startswith("/"):
        raise UnsafePathError("absolute path: %r" % user_path)
    parts = []
    for segment in path.split("/"):
        if segment in ("", "."):
            continue
        if segment == "..":
            if not parts:
                raise UnsafePathError("path escapes the upload root: %r" % user_path)
            parts.pop()
        else:
            parts.append(segment)
    if not parts:
        raise UnsafePathError("path resolves to the root itself: %r" % user_path)
    base = posixpath.normpath(root).rstrip("/")
    return base + "/" + "/".join(parts)
