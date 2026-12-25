#!/usr/bin/env bash
# Amendment 2 (docs/ruggieri_code_check_amendment_2.md): the offline part of the
# Ruggieri code check. Same steps and commands as the case and summary jobs of
# .github/workflows/ruggieri-code-check.yml, run one case at a time from private,
# SHA-256-checked field copies. Run from a clean checkout of main.
#
#   ruggieri_code_check_offline.sh env      <py3.12.14> <py3.11.x>
#   ruggieri_code_check_offline.sh synthetic
#   ruggieri_code_check_offline.sh cases    <private fields dir> <SHA256SUMS> <saved outputs dir>
#   ruggieri_code_check_offline.sh summary  <actions check dir> <saved outputs dir> <records dir> <actions run id>
#
# <SHA256SUMS> lists "<sha256>  <cohort>_<case>_forward.npz" lines from the run's
# provenance or the desktop manifest. A case whose field does not match stops the script.
set -euo pipefail
here=$(pwd)
mode=$1; shift
case "$mode" in
  env)
    "$1" -m venv ours-env
    ours-env/bin/python -m pip install --upgrade pip
    ours-env/bin/python -m pip install -c requirements-m6.txt -e . "SimpleITK==2.5.6" "remotezip==0.12.3"
    bash .github/ruggieri_their_env.sh "$2"
    "$2" --version
    ours-env/bin/python -m pip freeze
    their-env/bin/python -m pip freeze
    ;;
  synthetic)
    their-env/bin/python scripts/ruggieri_code_check_theirs.py synthetic --repo dir-uncertainty --out synthetic.npz
    their-env/bin/python scripts/ruggieri_code_check_offline_hash.py synthetic.npz
    ;;
  cases)
    fields=$1; sums=$2; saved=$3
    mkdir -p "$saved"
    ours-env/bin/python - "$here/results/ruggieri_code_check_offline/OFFLINE_CASES.json" > offline.tsv <<'PY'
import json, sys
folders = {"ldq": "results/open_lung_elastix/cases", "popi": "results/open_lung_elastix/cases",
           "abd": "results/abdomen_liver_elastix/cases", "liv": "results/abdomen_liver_elastix/cases"}
for c in json.load(open(sys.argv[1]))["cases"]:
    print(c["cohort"], c["case"], folders[c["cohort"]], sep="\t")
PY
    while IFS=$'\t' read -r cohort case folder; do
      key="${cohort}_${case}"
      if [ -s "$saved/$key.json" ]; then echo "$key already saved, not run again"; continue; fi
      work=$(mktemp -d)
      mkdir -p "$work/fields" "$work/check" "$work/checks"
      cp "$fields/${key}_forward.npz" "$fields/${key}_forward.json" "$work/fields/"
      want=$(awk -v f="${key}_forward.npz" '$2 == f {print $1}' "$sums")
      got=$(sha256sum "$work/fields/${key}_forward.npz" | cut -d' ' -f1)
      if [ -z "$want" ] || [ "$want" != "$got" ]; then
        echo "STOP: $key field sha256 $got does not match the record ($want)"; exit 1
      fi
      ours-env/bin/python scripts/ruggieri_code_check.py inputs --cohort "$cohort" --case "$case" \
        --fields "$work/fields" --record "$folder/${key}.json" --out "$work/check" --workdir "$work/prep"
      their-env/bin/python scripts/ruggieri_code_check_theirs.py sigma --repo dir-uncertainty \
        --inputs "$work/check/${key}_inputs.npz" --out "$work/check/${key}_theirs.npz"
      ours-env/bin/python scripts/ruggieri_code_check.py case \
        --inputs "$work/check/${key}_inputs.npz" --theirs "$work/check/${key}_theirs.npz" --out "$work/checks"
      cp "$work/checks/${key}.json" "$saved/${key}.json.part" && mv "$saved/${key}.json.part" "$saved/${key}.json"
      rm -rf "$work"
    done < offline.tsv
    ;;
  summary)
    actions=$1; saved=$2; records=$3; run=$4
    out=results/ruggieri_code_check
    test ! -e "$out/summary.json"
    mkdir -p checks "$out/cases"
    cp "$actions"/*.json checks/
    for f in "$saved"/*.json; do
      test ! -e "checks/$(basename "$f")" || { echo "STOP: $(basename "$f") in both sets"; exit 1; }
      cp "$f" checks/
    done
    ours-env/bin/python scripts/ruggieri_code_check.py export-calibration --out calibration_inputs.npz
    their-env/bin/python scripts/ruggieri_code_check_theirs.py calibration --repo dir-uncertainty \
      --inputs calibration_inputs.npz --out "$out/calibration_theirs.json"
    ours-env/bin/python scripts/ruggieri_code_check.py summary \
      --checks checks --calibration-theirs "$out/calibration_theirs.json" --out "$out" \
      --regenerated-records "$records"
    cp checks/*.json "$out/cases/"
    (cd checks && sha256sum *.json) > "$out/inputs.sha256"
    (cd "$records" && sha256sum *) >> "$out/inputs.sha256"
    printf '{\n  "workflow": "ruggieri-code-check.yml + scripts/ruggieri_code_check_offline.sh",\n  "amendment": "docs/ruggieri_code_check_amendment_2.md",\n  "actions_run_id": "%s",\n  "source_sha": "%s",\n  "their_commit": "796f2f6d8012ea13ab0aedb4f8ad7d4e8cea3a21",\n  "fields_run": "51627151279",\n  "machine": "%s"\n}\n' \
      "$run" "$(git rev-parse HEAD)" "$(uname -a)" > "$out/RUN.json"
    cp results/ruggieri_code_check_offline/OFFLINE_CASES.json "$out/OFFLINE_CASES.json"
    git checkout -b "ruggieri-code-check-results-${run}-offline"
    git add results/ruggieri_code_check
    git commit -m "Ruggieri code check records from run ${run} and the offline cases"
    git push origin "ruggieri-code-check-results-${run}-offline"
    ;;
  *) echo "unknown mode $mode"; exit 2 ;;
esac
