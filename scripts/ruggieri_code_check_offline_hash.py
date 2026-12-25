"""SHA-256 of arrays for the Amendment 2 environment match (phantom only).

    theirs: <python> ruggieri_code_check_offline_hash.py theirs synthetic.npz
    ours:   <python> ruggieri_code_check_offline_hash.py ours synthetic.npz

"theirs" hashes the arrays their code wrote for the made-up phantom. "ours" runs our
sigma_h on the same phantom and hashes it. Neither touches case data, so neither
reveals a code-check result.
"""

import hashlib
import json
import sys

import numpy as np


def _h(a: np.ndarray) -> list:
    return [
        list(a.shape),
        str(a.dtype),
        hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest(),
    ]


def theirs(path: str) -> dict:
    with np.load(path) as z:
        return {k: _h(z[k]) for k in sorted(z.files)}


def ours(path: str) -> dict:
    from truemargin import ruggieri_sigma as rs

    with np.load(path) as z:
        fixed, moving, dvf = z["fixed"], z["moving"], z["dvf_zyx"]
    body, body_m = rs.body_mask(fixed), rs.body_mask(moving)
    return {
        "ours_sigma_h": _h(
            np.asarray(rs.sigma_h(fixed, moving, dvf, body, body_m, (2.0, 2.0, 2.0)))
        )
    }


if __name__ == "__main__":
    mode, path = sys.argv[1], sys.argv[2]
    print(json.dumps({"theirs": theirs, "ours": ours}[mode](path), sort_keys=True))
