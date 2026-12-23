# TrueMargin

TrueMargin asks a practical question about image registration: when several ways of aligning two scans agree, is the alignment right?

It registers a scan pair several times with small changes, measures how much the results disagree at each point, and tests whether that spread tracks the real error. The studies in this repository check that on lung CT with expert landmarks, and report where it holds and where it does not.

This guide covers the software. The study results, protocols and dated reports are in the [research records](research.md).

| Page | What it covers |
|---|---|
| [Install](install.md) | One command, Python 3.12 to 3.14 |
| [Quick start](quickstart.md) | The command line: a 2-second demo and the saved-result checks |
| [About the demo](demo.md) | How the demo was designed, fixed before its first run, and what it shows |
| [Python tutorial](python.md) | Spread, error, ranking and a calibrated radius on a synthetic pair |
| [Command line](cli.md) | Every command, option and exit status |
| [API reference](api.md) | The supported public functions |
| [Changelog](changelog.md) | What changed in each version |

TrueMargin is research software. It is not a medical device and must not be used for clinical decisions.
