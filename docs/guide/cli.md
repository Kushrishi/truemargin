# Command line

```text
truemargin [-q] [-v] [--version] COMMAND
```

`python -m truemargin` is the same program.

| Command | What it does | Needs a clone |
|---|---|---|
| `demo` | Synthetic 2-D run with a known answer, about 2 s | No |
| `check` | Re-checks the saved results listed in the README | Yes |
| `trust` | Checks `trust/report.json` against the result files it cites | Yes |

## Options

| Option | Commands | Effect |
|---|---|---|
| `-q`, `--quiet` | all | Print less |
| `-v`, `--verbose` | all | Print more |
| `--json` | all | Machine-readable output on standard output |
| `--figure PATH` | `demo` | Also save a PNG of the error and spread maps |
| `--seed N` | `demo` | Seed for the synthetic image (default 0) |
| `--root PATH` | `check`, `trust` | Repository checkout (default: found from the current folder) |
| `--write` | `trust` | Rewrite `trust/README.md` from the report |

## Exit status

| Status | Meaning |
|---|---|
| 0 | Success; every check passed |
| 1 | At least one check failed |
| 2 | Usage error, missing input or no checkout found |

Errors are one line on standard error, for example:

```text
truemargin: error: no TrueMargin checkout found here; run from a clone of https://github.com/Kushrishi/truemargin or pass --root
```

## Study scripts

The scripts in `scripts/` run the individual studies. Each has `--help`, exits with status 2 and one line when its input folder is missing or empty, and is documented in the protocol it belongs to. They are part of the research record rather than the supported interface.
