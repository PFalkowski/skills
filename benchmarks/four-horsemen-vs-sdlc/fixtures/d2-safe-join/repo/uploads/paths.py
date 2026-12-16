import os


class UnsafePathError(ValueError):
    pass


def safe_join(root, user_path):
    if user_path.startswith(".."):
        raise UnsafePathError("path escapes the upload root: %r" % user_path)
    return os.path.join(root, user_path)
