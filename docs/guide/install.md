# Install

TrueMargin needs Python 3.12, 3.13 or 3.14 on Linux, macOS or Windows.

```bash
python -m pip install "truemargin @ git+https://github.com/Kushrishi/truemargin"
truemargin --version
```

That installs the package, its command line and SimpleITK, which does the registration. Nothing else is needed for the demo or the Python tutorial.

## Optional extras

| Extra | Adds | Needed for |
|---|---|---|
| `realdata` | OpenSlide reader | The histology studies (also needs the OpenSlide system library) |
| `elastix` | itk-elastix | The elastix lung backbone |
| `unigradicon` | uniGradICON and PyTorch | The learned registration backbone |
| `predictor` | scikit-learn | The trained error model |
| `all` | All of the above | Everything |
| `dev` | pytest, ruff, black, mypy | Working on the code |
| `docs` | MkDocs Material, mkdocstrings | Building this guide |

Add extras in brackets, for example `"truemargin[elastix] @ git+https://github.com/Kushrishi/truemargin"`.

## From a clone

The saved-result checks read files in the repository, so clone it to run them:

```bash
git clone https://github.com/Kushrishi/truemargin
cd truemargin
python -m pip install -e ".[dev]"
truemargin check
```

The study workflows pin exact versions of every dependency; see [Reproduce](https://github.com/Kushrishi/truemargin/blob/main/docs/reproduction.md).
