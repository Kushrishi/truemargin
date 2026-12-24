#!/usr/bin/env bash
# Their released code at one commit, in its own virtual environment with their
# pinned versions (registration engines left out; CPU torch). Protocol:
# docs/ruggieri_code_check_protocol.md. Usage: ruggieri_their_env.sh <python3.11>
set -euo pipefail
commit="796f2f6d8012ea13ab0aedb4f8ad7d4e8cea3a21"
git init -q dir-uncertainty
git -C dir-uncertainty fetch -q --depth 1 https://github.com/ruruggi/dir-uncertainty.git "$commit"
git -C dir-uncertainty checkout -q FETCH_HEAD
test "$(git -C dir-uncertainty rev-parse HEAD)" = "$commit"
"$1" -m venv their-env
their-env/bin/python -m pip install -q --upgrade pip
their-env/bin/python -m pip install -q "torch==2.0.1" --index-url https://download.pytorch.org/whl/cpu
their-env/bin/python -m pip install -q "numpy==1.26.4" "scipy==1.15.3" "pandas==3.0.1" \
  "matplotlib==3.10.8" "pillow==12.0.0" "scikit-image==0.26.0" "scikit-learn==1.8.0" \
  "pydicom==3.0.1" "nibabel==5.4.2" "pynrrd==1.1.3" "MedPy==0.5.2" "simpleitk==2.5.3"
their-env/bin/python -c "import torch, numpy; print('torch', torch.__version__, 'numpy', numpy.__version__)"
