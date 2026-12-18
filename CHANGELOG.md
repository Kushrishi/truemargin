# Changelog

All notable changes to the TrueMargin package. Study results have their own dated records in `docs/` and are not listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow [semantic versioning](https://semver.org/).

## [Unreleased]

### Added

- A supported public interface: `import truemargin as tm` gives the registration, ensemble, calibration, grouped conformal, comparator and demo functions listed in the API reference. Submodules load on first use.
- A user guide in `docs/guide/` (install, quick start, Python tutorial, command line, API reference), built with MkDocs in CI. The tutorial's code and printed output are checked by the tests.
- A release check in CI: build the sdist and wheel, check their metadata, install the wheel in a clean environment on Linux, Windows and macOS, and run the demo from it.
- Support for Python 3.13 and 3.14.

### Changed

- `truemargin demo` now uses the nine-member registration-settings ensemble that passed the project's prospective test, instead of the intensity-noise ensemble that failed it, on an image with a low-contrast patch. It also prints a split-conformal 90% radius. The design was fixed before the first run (`docs/guide/demo.md`). `run_demo` no longer takes `members`.
- SimpleITK is now a core dependency, so a plain install runs `truemargin demo` and the tutorial. The `realdata` extra still installs it, so older commands keep working.

## [0.1.0]

- The `truemargin` command (`demo`, `check`, `trust`), clear errors for missing inputs, input checks on the public functions, and the optional extras `elastix`, `unigradicon`, `predictor` and `all`.

[Unreleased]: https://github.com/Kushrishi/truemargin/compare/main...HEAD
[0.1.0]: https://github.com/Kushrishi/truemargin/tree/main
