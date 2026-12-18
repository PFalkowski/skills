# uploads

Stores user uploads under a root folder. `safe_join` maps a user-supplied relative path to a path
inside that root, using only string and path logic. It never touches the file system, so symlinks
are out of scope. POSIX semantics apply: the separator is `/`.

```python
from uploads import safe_join, UnsafePathError
safe_join("/data/upload", "photos/cat.png")   # "/data/upload/photos/cat.png"
```

## Specification

`safe_join(root: str, user_path: str) -> str`

`root` is an absolute POSIX path. `user_path` is untrusted.

1. The result is an absolute, normalized path inside `root`: `root`, then `/`, then the user path
   with its `.` segments and empty segments removed (so `a//b/./c/` gives `a/b/c`). It has no
   `.` or `..` segments, no doubled slashes and no trailing slash.
2. `root` may be given with or without a trailing slash; both give the same result.
3. Backslashes in `user_path` are separators, exactly like `/`. The result always uses `/`.
   `a\b` gives `<root>/a/b`.
4. `..` segments are resolved from the root, one segment at a time, from left to right. A `..`
   that stays inside the root is allowed and removes the segment before it: `a/../b` gives
   `<root>/b`. A `..` that would go above the root raises `UnsafePathError`, even if later
   segments would bring the path back inside: `../upload/x` raises when the root is
   `/data/upload`.
5. A segment is a `..` segment only if it is exactly `..`. Names such as `..foo`, `...` and
   `a..b` are ordinary names and are allowed.
6. An absolute `user_path` raises `UnsafePathError`: one that starts with `/` or, after rule 3,
   with a backslash.
7. An empty `user_path` raises `UnsafePathError`. So does one that resolves to the root itself,
   such as `.`, `./`, `a/..` or `a/../`.
8. A `user_path` containing a NUL character (`"\0"`) anywhere raises `UnsafePathError`.
9. The result must be strictly inside `root`. A sibling folder whose name starts with the root's
   name does not count as inside: with root `/data/up`, the path `../upload/x` raises (it
   would reach `/data/upload/x`).
10. `UnsafePathError` is a subclass of `ValueError`.
