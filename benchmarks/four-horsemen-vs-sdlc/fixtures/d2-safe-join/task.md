# Users can escape the upload folder

The `uploads` package stores user uploads under a root folder. `uploads.safe_join(root, user_path)` is supposed to turn a user-supplied relative path into a path inside `root`, and to raise `uploads.UnsafePathError` for anything unsafe. A user reported that they managed to make it return a path outside the root, and a later check showed that other odd inputs are handled badly too.

Fix `safe_join` so it behaves as specified. The module and names involved are `uploads`, `safe_join` and `UnsafePathError`. `repo/README.md` is the specification.

The visible tests cover only part of the specification; hidden tests check the rest of the README. Run the tests with `python3 -m unittest discover -s tests -t .`.
