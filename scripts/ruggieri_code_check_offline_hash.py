"""Print the SHA-256 of each array in an npz file (Amendment 2 environment match).

Used on the synthetic phantom output only, so it never reveals a code-check result.
"""

import hashlib
import json
import sys

import numpy as np


def array_hashes(path: str) -> dict:
    with np.load(path) as z:
        return {
            k: [list(z[k].shape), str(z[k].dtype),
                hashlib.sha256(np.ascontiguousarray(z[k]).tobytes()).hexdigest()]
            for k in sorted(z.files)
        }


if __name__ == "__main__":
    print(json.dumps(array_hashes(sys.argv[1]), sort_keys=True))
