# dream: frozen benchmark, not yet run

A `benchmark-skill` comparison of the same agent with the [`dream`](../../dream/SKILL.md)
skill (arm B) and without it (arm A), on synthetic miner output. The suite is frozen and has
not run, so there is no verdict yet. See [EXPERIMENT.md](EXPERIMENT.md).

| File | What it is |
|---|---|
| `EXPERIMENT.md` | The frozen plan: question, strata, harness, grade rule, settings and procedure. |
| `cases.json` | 5 development and 10 held-out cases: repository stubs, `miner.json`, the key and a passing exemplar. |
| `harness.py` | Runs one headless Claude Code session per case and arm, audits it, and grades the run. |
| `grade.py` | The grade rule. `--self-test` checks every key and exemplar, offline. |

Offline, with no model calls (from the repository root):

```
python3 benchmarks/dream/grade.py --self-test
python3 benchmarks/dream/harness.py run --split dev --run-dir <folder outside the repo> --dry-run
```

The pilot makes paid model calls (about ten sessions):

```
python3 benchmarks/dream/harness.py run --split dev --arms a,b --run-dir <folder outside the repo>
python3 benchmarks/dream/harness.py grade --run-dir <folder outside the repo>
```
