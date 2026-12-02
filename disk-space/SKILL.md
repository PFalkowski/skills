---
name: disk-space
description: 'Find what fills a disk or folder; use for "what takes space", "biggest files", "no space left on device".'
license: MIT
metadata:
  author: Piotr Falkowski
  copyright: "© 2026 Piotr Falkowski"
  source: https://github.com/PFalkowski/skills
---

Find, not fix: report what is big and let the user decide. Never delete.

## Zero-install first

Use this when free space is low or there is no .NET SDK. It sizes a folder. On Linux and macOS it also lists the children.

- Windows (cmd; PowerShell: `robocopy` is the same, quote with `"..."`): `robocopy "<dir>" NULL /l /e /nfl /ndl /njh /bytes /r:0 /w:0`. Read the `Bytes :` line. It gives one total, so run it once per child folder for a breakdown. Much faster than `du` on NTFS.
- Linux and macOS (quote with `'...'`): GNU `du -xh --max-depth=1 '<path>' | sort -h`. It prints nothing until done, because `sort` buffers. On macOS use `du -xh -d 1`.

## Per-file ranking with DiskSpaceAnalyzer

Needs a .NET SDK and free space: restore and build write a NuGet cache (about 125 MB measured on Linux) and bin/obj (under 1 MB) before it scans. It runs on Linux as well as Windows.

Clone <https://github.com/PFalkowski/DiskSpaceAnalyzer>, then run, quoting the path as above:

`dotnet run -c Release --project <clone>/DiskSpaceAnalyzer -- "<path>" --top 20`

`--top` lists the biggest individual files, not folder totals. Use the fallback above for per-folder sizes (on Windows, one `robocopy` run per folder).

Without `--top` it opens an interactive explorer; agents cannot drive it.

## Before suggesting a delete

- Biggest is not deletable. Inside a git repository, confirm the file is untracked and ignored (`git ls-files <file>`, `git check-ignore <file>`) first.
- On Windows, an `ext4.vhdx` is one opaque file. Compare `wsl -d <distro> -- df -h /` with its size: the gap is reclaimable only by compacting. Also run `docker system df`, since build cache is invisible to a file walk.
