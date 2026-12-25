#!/usr/bin/env bash
# Amendment 2 (docs/ruggieri_code_check_amendment_2.md): the offline part of the
# Ruggieri code check. Same commands as the case and summary jobs of
# .github/workflows/ruggieri-code-check.yml, run one case at a time from private,
# SHA-256-checked copies. Run from a clean checkout of main, in this order:
#
#   env       <python3.12.14> <python3.11.x> <env record from an Actions case job>
#   synthetic <phantom hashes printed by the pull-request run, as one JSON file>
#   fields    <private copy of run 51627151279> <desktop retry dir> <out fields dir>
#   records   <private copy of run 51627151279> <desktop retry dir> <out records dir>
#   cases     <fields dir> <saved outputs dir> [--rerun-failed]
#   summary   <Actions check run id> <saved outputs dir> <records dir>
#
# The private copy holds the run's artifact zips and VERIFY.tsv (name, OK, sha256:digest),
# checked against GitHub's digests. The desktop retry dir holds, per retried job, the
# files the register and score steps write and their .sha256 files.
set -euo pipefail
REPO=Kushrishi/truemargin
FIELDS_RUN=51627151279
CANCELLED=51596860156   # the 24 Dec dispatch with no result (Amendment 1, Why)
OFFLINE=results/ruggieri_code_check_offline/OFFLINE_CASES.json
mode=$1; shift

clean_main() {
  git fetch -q origin main
  test "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)"
  test -z "$(git status --porcelain --untracked-files=no)"
}

offline_keys() {
  python3 -c 'import json,sys; [print(c["cohort"]+"_"+c["case"]) for c in json.load(open(sys.argv[1]))["cases"]]' "$OFFLINE"
}

# verify_zip <private dir> <artifact name> <dest dir>: zip digest from VERIFY.tsv, then unzip
verify_zip() {
  local dir=$1 name=$2 dest=$3 want got
  want=$(awk -F'\t' -v n="$name" '$1 == n && $2 == "OK" {print $3}' "$dir/VERIFY.tsv" | tail -1)
  got="sha256:$(sha256sum "$dir/$name.zip" | cut -d' ' -f1)"
  [ -n "$want" ] && [ "$want" = "$got" ] || { echo "STOP: $name.zip $got is not $want"; exit 1; }
  unzip -q -o "$dir/$name.zip" -d "$dest" </dev/null
}

case "$mode" in
  env)
    clean_main
    test "$(nproc)" = 4   # the runners have 4 cores; thread defaults then match
    record=$3
    sed -n '/^--- our pip freeze/,/^--- their pip freeze/p' "$record" | grep -v '^---' | grep -v '^-e ' > ours-constraints.txt
    sed -n '/^--- their pip freeze/,$p' "$record" | grep -v '^---' > their-constraints.txt
    "$1" -m venv ours-env
    ours-env/bin/python -m pip install -q "pip==$(grep -oP '^pip==\K.*' ours-constraints.txt || ours-env/bin/python -m pip --version | cut -d' ' -f2)"
    PIP_CONSTRAINT="$PWD/ours-constraints.txt" ours-env/bin/python -m pip install -q -e . "SimpleITK==2.5.6" "remotezip==0.12.3"
    PIP_CONSTRAINT="$PWD/their-constraints.txt" bash .github/ruggieri_their_env.sh "$2"
    ours-env/bin/python -VV; their-env/bin/python -VV
    diff <(ours-env/bin/python -m pip freeze | grep -v '^-e ' | sort) <(sort ours-constraints.txt)
    diff <(their-env/bin/python -m pip freeze | sort) <(sort their-constraints.txt)
    echo "ENV MATCH"
    ;;
  synthetic)
    want=$1
    their-env/bin/python scripts/ruggieri_code_check_theirs.py synthetic --repo dir-uncertainty --out synthetic.npz </dev/null
    got=$(python3 -c 'import json,sys; print(json.dumps({**json.loads(sys.argv[1]), **json.loads(sys.argv[2])}, sort_keys=True))' \
      "$(their-env/bin/python scripts/ruggieri_code_check_offline_hash.py theirs synthetic.npz)" \
      "$(ours-env/bin/python scripts/ruggieri_code_check_offline_hash.py ours synthetic.npz)")
    test "$got" = "$(python3 -c 'import json,sys; print(json.dumps(json.load(open(sys.argv[1])), sort_keys=True))' "$want")" \
      || { echo "STOP: phantom hashes differ from Actions"; echo "$got"; exit 1; }
    echo "PHANTOM MATCH"
    ;;
  fields)
    priv=$1; desk=$2; out=$3
    mkdir -p "$out"; : > "$out/SHA256SUMS"
    for key in $(offline_keys); do
      cohort=${key%%_*}; case=${key#*_}
      prefix=$([ "$cohort" = ldq ] || [ "$cohort" = popi ] && echo elx-fields || echo abl-fields)
      f="${key}_forward"
      if [ -s "$desk/$f.npz" ]; then
        (cd "$desk" && grep -E " ($f\.npz|$f\.json)$" "${key}_forward.sha256" | sha256sum -c --quiet)
        cp "$desk/$f.npz" "$desk/$f.json" "$out/"
        grep -E " ($f\.npz|$f\.json)$" "$desk/${key}_forward.sha256" >> "$out/SHA256SUMS"
      elif [ -s "$priv/$prefix-$cohort-$case-forward.zip" ]; then
        tmp=$(mktemp -d)
        verify_zip "$priv" "$prefix-$cohort-$case-forward" "$tmp/f"
        verify_zip "$priv" "regen-prov-$cohort-$case-forward" "$tmp/p"
        (cd "$tmp/f" && sha256sum -c --quiet "$tmp/p/${key}_forward.sha256")
        cp "$tmp/f/$f.npz" "$tmp/f/$f.json" "$out/"
        cat "$tmp/p/${key}_forward.sha256" >> "$out/SHA256SUMS"
        rm -rf "$tmp"
      else
        echo "$key: no forward field (stays unchecked)"
      fi
    done
    ;;
  records)
    priv=$1; desk=$2; out=$3
    mkdir -p "$out"
    test -z "$(ls -A "$out")"
    tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
    for z in "$priv"/regen-record-*.zip; do
      name=$(basename "$z" .zip)
      verify_zip "$priv" "$name" "$tmp/$name"
      # the score step's .record.sha256 also lists itself (made before it was written),
      # so only its .json lines are checked
      (cd "$tmp/$name" && grep '\.json$' ./*.record.sha256 | sha256sum -c --quiet)
      cp "$tmp/$name"/*.json "$out/"
    done
    for s in "$desk"/*.record.sha256; do
      [ -e "$s" ] || continue
      (cd "$desk" && grep '\.json$' "$(basename "$s")" | sha256sum -c --quiet)
      key=$(basename "$s" .record.sha256)
      cp "$desk/$key.json" "$out/$key.json"   # the retry's record replaces the first pass
      echo "$key: desktop record"
    done
    test "$(ls "$out"/*.json | wc -l)" = 98
    (cd "$out" && sha256sum ./*.json) > "$out.sha256"
    ;;
  cases)
    fields=$1; saved=$2; rerun=${3:-}
    mkdir -p "$saved"
    for key in $(offline_keys); do
      [ -s "$saved/$key.json" ] && { echo "$key saved, not run again"; continue; }
      if [ -e "$saved/$key.failed" ]; then
        [ "$rerun" = --rerun-failed ] && [ ! -e "$saved/$key.rerun" ] || { echo "$key failed, no rerun left"; continue; }
        mv "$saved/$key.failed" "$saved/$key.failed.1"; touch "$saved/$key.rerun"
      fi
      cohort=${key%%_*}; case=${key#*_}
      folder=$([ "$cohort" = ldq ] || [ "$cohort" = popi ] && echo results/open_lung_elastix/cases || echo results/abdomen_liver_elastix/cases)
      (
        set -euo pipefail
        work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
        mkdir -p "$work/fields" "$work/check" "$work/checks"
        cp "$fields/${key}_forward.npz" "$fields/${key}_forward.json" "$work/fields/"
        (cd "$work/fields" && grep -E " ${key}_forward\.(npz|json)$" "$fields/SHA256SUMS" | sha256sum -c --quiet)
        ours-env/bin/python scripts/ruggieri_code_check.py inputs --cohort "$cohort" --case "$case" \
          --fields "$work/fields" --record "$folder/${key}.json" --out "$work/check" --workdir "$work/prep"
        their-env/bin/python scripts/ruggieri_code_check_theirs.py sigma --repo dir-uncertainty \
          --inputs "$work/check/${key}_inputs.npz" --out "$work/check/${key}_theirs.npz"
        ours-env/bin/python scripts/ruggieri_code_check.py case \
          --inputs "$work/check/${key}_inputs.npz" --theirs "$work/check/${key}_theirs.npz" --out "$work/checks"
        cp "$work/checks/${key}.json" "$saved/${key}.json.part" && mv "$saved/${key}.json.part" "$saved/${key}.json"
      ) </dev/null > "$saved/$key.log" 2>&1 || { mv "$saved/$key.log" "$saved/$key.failed"; echo "$key FAILED"; }
    done
    ;;
  summary)
    run=$1; saved=$2; records=$3
    clean_main
    out=results/ruggieri_code_check
    test ! -e "$out/summary.json"
    # the Actions check: the workflow's only dispatch (besides the cancelled one), from
    # main at this commit, completed, at most one re-run attempt; regeneration never re-run
    others=$(gh api "repos/$REPO/actions/workflows/ruggieri-code-check.yml/runs?event=workflow_dispatch&per_page=100" \
      --jq "[.workflow_runs[] | select(.id != $run and .id != $CANCELLED)] | length")
    test "$others" = 0
    gh api "repos/$REPO/actions/runs/$run" --jq '[.status, .head_branch, .head_sha, .run_attempt] | @tsv' > run.tsv
    IFS=$'\t' read -r status branch sha attempt < run.tsv
    test "$status" = completed && test "$branch" = main && test "$sha" = "$(git rev-parse HEAD)" && test "$attempt" -le 2
    test "$(gh api "repos/$REPO/actions/runs/$FIELDS_RUN" --jq .run_attempt)" = 1
    mkdir -p checks actions-zips "$out/cases"
    for p in 1 2; do
      gh api "repos/$REPO/actions/runs/$run/artifacts?per_page=100&page=$p" \
        --jq '.artifacts[] | select(.name | startswith("ruggieri-check-")) | [.id, .name, .digest] | @tsv'
    done > actions.tsv
    while IFS=$'\t' read -r id name digest; do
      gh api "repos/$REPO/actions/artifacts/$id/zip" > "actions-zips/$name.zip"
      test "sha256:$(sha256sum "actions-zips/$name.zip" | cut -d' ' -f1)" = "$digest"
      unzip -q -o "actions-zips/$name.zip" -d checks </dev/null
    done < actions.tsv
    python3 - "$OFFLINE" "$saved" <<'PY'
import json, pathlib, sys
offline = {c["cohort"] + "_" + c["case"] for c in json.load(open(sys.argv[1]))["cases"]}
planned = {p.stem for p in pathlib.Path("results/ruggieri_head_to_head/sigma_h").glob("*.json")}
actions = {p.stem for p in pathlib.Path("checks").glob("*.json")}
saved = pathlib.Path(sys.argv[2])
done = {p.stem for p in saved.glob("*.json")}
failed = {p.stem for p in saved.glob("*.failed")}
assert len(planned) == 98 and offline <= planned, "case lists"
assert not actions & offline, f"offline cases in the Actions set: {sorted(actions & offline)}"
assert actions <= planned - offline, "unknown Actions cases"
assert done <= offline and not done & failed, "saved set"
missing = sorted(offline - done - failed)
assert not missing, f"offline cases never run: {missing}"
print(f"Actions {len(actions)} of {len(planned - offline)}; offline {len(done)} done, {len(failed)} failed (unchecked)")
PY
    cp "$saved"/*.json checks/ 2>/dev/null || true
    ours-env/bin/python scripts/ruggieri_code_check.py export-calibration --out calibration_inputs.npz
    their-env/bin/python scripts/ruggieri_code_check_theirs.py calibration --repo dir-uncertainty \
      --inputs calibration_inputs.npz --out "$out/calibration_theirs.json"
    ours-env/bin/python scripts/ruggieri_code_check.py summary \
      --checks checks --calibration-theirs "$out/calibration_theirs.json" --out "$out" \
      --regenerated-records "$records"
    cp checks/*.json "$out/cases/"
    cp "$OFFLINE" "$out/OFFLINE_CASES.json"
    { (cd checks && sha256sum ./*.json); (cd "$records" && sha256sum ./*.json); sha256sum "$OFFLINE"; } > "$out/inputs.sha256"
    printf '{\n  "workflow": "ruggieri-code-check.yml + scripts/ruggieri_code_check_offline.sh",\n  "amendment": "docs/ruggieri_code_check_amendment_2.md",\n  "actions_run_id": "%s",\n  "actions_run_attempt": "%s",\n  "source_sha": "%s",\n  "their_commit": "796f2f6d8012ea13ab0aedb4f8ad7d4e8cea3a21",\n  "fields_run": "%s",\n  "machine": "%s",\n  "inputs_sha256_file_sha256": "%s"\n}\n' \
      "$run" "$attempt" "$(git rev-parse HEAD)" "$FIELDS_RUN" "$(uname -srm)" \
      "$(sha256sum "$out/inputs.sha256" | cut -d' ' -f1)" > "$out/RUN.json"
    git checkout -b "ruggieri-code-check-results-${run}-offline"
    git add results/ruggieri_code_check
    git commit -m "Ruggieri code check records from run ${run} and the offline cases"
    git push origin "ruggieri-code-check-results-${run}-offline"
    ;;
  *) echo "unknown mode $mode"; exit 2 ;;
esac
