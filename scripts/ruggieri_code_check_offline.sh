#!/usr/bin/env bash
# Amendment 2 (docs/ruggieri_code_check_amendment_2.md): the offline part of the
# Ruggieri code check. Same commands as the case and summary jobs of
# .github/workflows/ruggieri-code-check.yml, run one case at a time from private,
# SHA-256-checked copies. Run in this order, from a clean checkout of the Actions
# check run's commit (<run> = that run's id):
#
#   env       <run> <python3.12.14> <python3.11.x>
#   synthetic <run> <phantom hashes printed by the pull-request run, as one JSON file>
#   fields    <run> <private copy of run 51627151279> <desktop retry outputs> <out fields dir>
#   records   <run> <private copy of run 51627151279> <desktop retry outputs> <RETRY_LIST.json> <out records dir>
#   cases     <run> <fields dir> <saved outputs dir> <RETRY_LIST.json> [--rerun-failed]
#   summary   <run> <saved outputs dir> <records dir> <fields dir> <RETRY_LIST.json>
#
# The private copy holds the run's artifact zips and VERIFY.tsv (name, OK, sha256:digest),
# checked against GitHub's digests and refreshed after the first attempt ended. The
# desktop retry outputs folder holds only what the retried register and score steps
# wrote, with their .sha256 files. Keep any other copies, such as the private forward
# fields used to score a retried reverse, in a different folder.
set -euo pipefail
# The Actions runner pool mixes CPUs with and without AVX-512 (EPYC 7763 has none; EPYC
# 9V45/9V74 and Xeon 8573C have it), and numpy picks its SIMD path by CPU, so the last
# bits of our sigma_h differ between runners. Offline, both sides are pinned to the
# AVX2 (X86_V3) path, as on an EPYC 7763 runner; the phantom test checks this.
export NPY_DISABLE_CPU_FEATURES="AVX512_SPR AVX512_ICL X86_V4"
export ATEN_CPU_CAPABILITY=avx2
REPO=Kushrishi/truemargin
FIELDS_RUN=51627151279
CANCELLED=51596860156   # the 24 Dec dispatch with no result (Amendment 1, Why)
OFFLINE=results/ruggieri_code_check_offline/OFFLINE_CASES.json
FROZEN="docs/ruggieri_code_check_protocol.md docs/ruggieri_code_check_amendment_1.md
  docs/ruggieri_code_check_amendment_2.md .github/workflows/ruggieri-code-check.yml
  .github/workflows/ruggieri-fields-regenerate.yml .github/ruggieri_their_env.sh
  scripts/ruggieri_code_check.py scripts/ruggieri_code_check_theirs.py
  scripts/ruggieri_code_check_offline.sh scripts/ruggieri_code_check_offline_hash.py $OFFLINE"
mode=$1; shift

# at_run_commit <run>: checkout is clean, at the Actions run's commit, and the frozen
# files are unchanged on main since then
at_run_commit() {
  local sha
  sha=$(gh api "repos/$REPO/actions/runs/$1" --jq .head_sha)
  test "$(git rev-parse HEAD)" = "$sha"
  test -z "$(git status --porcelain --untracked-files=no)"
  git fetch -q origin main
  # shellcheck disable=SC2086
  git diff --quiet origin/main HEAD -- $FROZEN
}

# the offline set must be Lung-DIR-QA 1 to 17 plus every forward entry of RETRY_LIST
offline_rule() {
  retry_from_branch "$1"
  python3 - "$OFFLINE" "$1" <<'PY'
import json, sys
offline = {c["cohort"] + "_" + c["case"] for c in json.load(open(sys.argv[1]))["cases"]}
retry = json.load(open(sys.argv[2]))["jobs"]
want = {f"ldq_case{i}" for i in range(1, 18)}
want |= {j["cohort"] + "_" + j["case"] for j in retry if j["direction"] == "forward"}
assert offline == want, f"OFFLINE_CASES differs from the rule: {sorted(offline ^ want)}"
PY
}

offline_keys() {
  python3 -c 'import json,sys; [print(c["cohort"]+"_"+c["case"]) for c in json.load(open(sys.argv[1]))["cases"]]' "$OFFLINE"
}

DESK_BRANCH=ruggieri-regenerated-$FIELDS_RUN-desktop

# the RETRY_LIST passed in must be the one pushed with the desktop manifest
retry_from_branch() {
  git fetch -q origin "$DESK_BRANCH"
  diff <(git show "origin/$DESK_BRANCH:results/ruggieri_regenerated_desktop/RETRY_LIST.json") "$1"
}

# fetch_checks <run> <dest>: the run's ruggieri-check-* artifacts, each zip checked
# against GitHub's digest, unzipped into <dest>
fetch_checks() {
  local run=$1 dest=$2 p id name digest
  rm -rf "$dest" "$dest-zips"; mkdir -p "$dest" "$dest-zips"
  for p in 1 2; do
    gh api "repos/$REPO/actions/runs/$run/artifacts?per_page=100&page=$p" \
      --jq '.artifacts[] | select(.name | startswith("ruggieri-check-")) | [.id, .name, .digest] | @tsv'
  done > "$dest-zips/list.tsv"
  while IFS=$'\t' read -r id name digest; do
    gh api "repos/$REPO/actions/artifacts/$id/zip" > "$dest-zips/$name.zip"
    test "sha256:$(sha256sum "$dest-zips/$name.zip" | cut -d' ' -f1)" = "$digest"
    unzip -q -o "$dest-zips/$name.zip" -d "$dest" </dev/null
  done < "$dest-zips/list.tsv"
}

prefix_of() { case "$1" in ldq|popi) echo elx-fields ;; *) echo abl-fields ;; esac; }
folder_of() { case "$1" in ldq|popi) echo results/open_lung_elastix/cases ;; *) echo results/abdomen_liver_elastix/cases ;; esac; }

# verify_zip <private dir> <artifact name> <dest dir>: zip digest from VERIFY.tsv, then unzip
verify_zip() {
  local dir=$1 name=$2 dest=$3 want got
  want=$(awk -F'\t' -v n="$name" '$1 == n && $2 == "OK" {print $3}' "$dir/VERIFY.tsv" | tail -1)
  got="sha256:$(sha256sum "$dir/$name.zip" | cut -d' ' -f1)"
  [ -n "$want" ] && [ "$want" = "$got" ] || { echo "STOP: $name.zip $got is not $want"; exit 1; }
  unzip -q -o "$dir/$name.zip" -d "$dest" </dev/null
}

# the env records of the Actions case jobs, without the CPU lines (runners differ)
record_part() { grep -v 'Model name' "$1" | grep -vE '^[0-9]+$'; }
freeze_part() {  # <record> <our|their>
  sed -n "/^--- $2 pip freeze/,/^--- /p" "$1" | grep -v '^---' | grep -v '^-e ' | grep -v '^#' | sort
}

case "$mode" in
  env)
    run=$1; py312=$2; py311=$3
    at_run_commit "$run"
    fetch_checks "$run" env-records; records=env-records
    test "$(nproc)" = 4   # the runners have 4 cores; thread defaults then match
    first=$(ls "$records"/env_*.txt | head -1)
    for r in "$records"/env_*.txt; do diff <(record_part "$first") <(record_part "$r"); done
    freeze_part "$first" our > ours-constraints.txt
    freeze_part "$first" their > their-constraints.txt
    rm -rf ours-env their-env dir-uncertainty
    "$py312" -m venv ours-env
    PIP_CONSTRAINT="$PWD/ours-constraints.txt" ours-env/bin/python -m pip install -q -e . "SimpleITK==2.5.6" "remotezip==0.12.3"
    PIP_CONSTRAINT="$PWD/their-constraints.txt" bash .github/ruggieri_their_env.sh "$py311"
    diff <(ours-env/bin/python -m pip freeze | grep -v '^-e ' | grep -v '^#' | sort) ours-constraints.txt
    diff <(their-env/bin/python -m pip freeze | grep -v '^#' | sort) their-constraints.txt
    # version numbers only: the builds differ (setup-python vs the container's Python)
    diff <({ ours-env/bin/python -V; their-env/bin/python -V; }) <(grep -E '^Python ' "$first" | cut -d' ' -f1-2 | head -2)
    git rev-parse HEAD > env.ok
    echo "ENV MATCH"
    ;;
  synthetic)
    run=$1; want=$2
    at_run_commit "$run"
    test "$(cat env.ok)" = "$(git rev-parse HEAD)"
    their-env/bin/python scripts/ruggieri_code_check_theirs.py synthetic --repo dir-uncertainty --out synthetic.npz </dev/null
    got=$(python3 -c 'import json,sys; print(json.dumps({**json.loads(sys.argv[1]), **json.loads(sys.argv[2])}, sort_keys=True))' \
      "$(their-env/bin/python scripts/ruggieri_code_check_offline_hash.py theirs synthetic.npz)" \
      "$(ours-env/bin/python scripts/ruggieri_code_check_offline_hash.py ours synthetic.npz)")
    test "$got" = "$(python3 -c 'import json,sys; print(json.dumps(json.load(open(sys.argv[1])), sort_keys=True))' "$want")" \
      || { echo "STOP: phantom hashes differ from Actions"; echo "$got"; exit 1; }
    git rev-parse HEAD > phantom.ok
    echo "PHANTOM MATCH"
    ;;
  fields)
    run=$1; priv=$2; desk=$3; out=$4
    at_run_commit "$run"
    mkdir -p "$out"; : > "$out/SHA256SUMS"
    for key in $(offline_keys); do
      cohort=${key%%_*}; case=${key#*_}
      prefix=$(prefix_of "$cohort"); f="${key}_forward"
      if [ -s "$desk/$f.npz" ]; then
        (cd "$desk" && grep -E " ($f\.npz|$f\.json)$" "$f.sha256" | sha256sum -c --quiet)
        cp "$desk/$f.npz" "$desk/$f.json" "$out/"
        grep -E " ($f\.npz|$f\.json)$" "$desk/$f.sha256" >> "$out/SHA256SUMS"
      elif [ -s "$priv/$prefix-$cohort-$case-forward.zip" ]; then
        tmp=$(mktemp -d)
        verify_zip "$priv" "$prefix-$cohort-$case-forward" "$tmp/f"
        verify_zip "$priv" "regen-prov-$cohort-$case-forward" "$tmp/p"
        (cd "$tmp/f" && sha256sum -c --quiet "$tmp/p/$f.sha256")
        cp "$tmp/f/$f.npz" "$tmp/f/$f.json" "$out/"
        cat "$tmp/p/$f.sha256" >> "$out/SHA256SUMS"
        rm -rf "$tmp"
      else
        echo "$key: no forward field (stays unchecked)"
      fi
    done
    ;;
  records)
    run=$1; priv=$2; desk=$3; retry=$4; out=$5
    at_run_commit "$run"
    offline_rule "$retry"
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
    test "$(ls "$out"/*.json | wc -l)" = 98
    want=$(python3 -c 'import json,sys; print(" ".join(sorted({j["cohort"]+"_"+j["case"] for j in json.load(open(sys.argv[1]))["jobs"]})))' "$retry")
    got=$(cd "$desk" && { ls ./*.record.sha256 2>/dev/null || true; } | sed 's#^\./##; s#\.record\.sha256$##' | sort | tr '\n' ' ' | sed 's/ $//')
    test "$got" = "$want" || { echo "STOP: desktop records ($got) are not the retried cases ($want)"; exit 1; }
    for key in $want; do
      (cd "$desk" && grep '\.json$' "$key.record.sha256" | sha256sum -c --quiet)
      # and it is the record pushed with the desktop manifest
      test "$(sha256sum < "$desk/$key.json")" = \
        "$(git show "origin/$DESK_BRANCH:results/ruggieri_regenerated_desktop/records/$key.json" | sha256sum)"
      cp "$desk/$key.json" "$out/$key.json"   # the retry's record replaces the first pass
    done
    (cd "$out" && sha256sum ./*.json) > "$out.sha256"
    ;;
  _one_case)   # internal: one case, as its own process, so every failure stops it
    key=$1; fields=$2; saved=$3
    cohort=${key%%_*}; case=${key#*_}; folder=$(folder_of "$cohort")
    work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
    mkdir -p "$work/fields" "$work/check" "$work/checks"
    cp "$fields/${key}_forward.npz" "$fields/${key}_forward.json" "$work/fields/"
    test "$(grep -cE " ${key}_forward\.(npz|json)$" "$fields/SHA256SUMS")" = 2
    (cd "$work/fields" && grep -E " ${key}_forward\.(npz|json)$" "$fields/SHA256SUMS" | sha256sum -c --quiet)
    ours-env/bin/python scripts/ruggieri_code_check.py inputs --cohort "$cohort" --case "$case" \
      --fields "$work/fields" --record "$folder/${key}.json" --out "$work/check" --workdir "$work/prep"
    their-env/bin/python scripts/ruggieri_code_check_theirs.py sigma --repo dir-uncertainty \
      --inputs "$work/check/${key}_inputs.npz" --out "$work/check/${key}_theirs.npz"
    ours-env/bin/python scripts/ruggieri_code_check.py case \
      --inputs "$work/check/${key}_inputs.npz" --theirs "$work/check/${key}_theirs.npz" --out "$work/checks"
    cp "$work/checks/${key}.json" "$saved/${key}.json.part"
    mv "$saved/${key}.json.part" "$saved/${key}.json"
    ;;
  cases)
    run=$1; fields=$2; saved=$3; retry=$4; rerun=${5:-}
    at_run_commit "$run"
    offline_rule "$retry"
    test "$(cat env.ok)" = "$(git rev-parse HEAD)" && test "$(cat phantom.ok)" = "$(git rev-parse HEAD)"
    mkdir -p "$saved"
    for key in $(offline_keys); do
      [ -s "$saved/$key.json" ] && { echo "$key saved, not run again"; continue; }
      if [ -e "$saved/$key.failed" ]; then
        [ "$rerun" = --rerun-failed ] && [ ! -e "$saved/$key.rerun" ] || { echo "$key failed, no rerun left"; continue; }
        mv "$saved/$key.failed" "$saved/$key.failed.1"; touch "$saved/$key.rerun"
      fi
      if [ ! -s "$fields/${key}_forward.npz" ]; then
        echo "no forward field" > "$saved/$key.failed"; echo "$key FAILED (no field)"; continue
      fi
      # its own process: set -e then holds inside, which it would not in a subshell before ||
      if bash -euo pipefail "$0" _one_case "$key" "$fields" "$saved" </dev/null > "$saved/$key.log" 2>&1; then
        echo "$key done"
      else
        rm -f "$saved/$key.json.part"; mv "$saved/$key.log" "$saved/$key.failed"; echo "$key FAILED"
      fi
    done
    ;;
  summary)
    run=$1; saved=$2; records=$3; fields=$4; retry=$5
    at_run_commit "$run"
    offline_rule "$retry"
    out=results/ruggieri_code_check
    test ! -e "$out/summary.json"
    # the Actions check: the only dispatch whose case jobs started (besides the cancelled
    # one), completed, at most one re-run attempt; regeneration never re-run
    python3 - "$REPO" "$run" "$CANCELLED" <<'PY'
import json, subprocess, sys
repo, run, cancelled = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
def api(path):
    return json.loads(subprocess.check_output(["gh", "api", path]))
runs = api(f"repos/{repo}/actions/workflows/ruggieri-code-check.yml/runs?event=workflow_dispatch&per_page=100")["workflow_runs"]
started = []
for r in runs:
    if r["id"] in (run, cancelled):
        continue
    jobs = api(f"repos/{repo}/actions/runs/{r['id']}/jobs?filter=all&per_page=100")["jobs"]
    if any(j["name"].startswith("case") and j["conclusion"] != "skipped" and j["started_at"] for j in jobs):
        started.append(r["id"])
assert not started, f"other dispatches ran case jobs: {started}"
PY
    gh api "repos/$REPO/actions/runs/$run" --jq '[.status, .head_branch, .run_attempt] | @tsv' > run.tsv
    IFS=$'\t' read -r status branch attempt < run.tsv
    test "$status" = completed && test "$branch" = main && test "$attempt" -le 2
    test "$(gh api "repos/$REPO/actions/runs/$FIELDS_RUN" --jq .run_attempt)" = 1
    fetch_checks "$run" checks
    mkdir -p "$out/cases"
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
    for f in "$saved"/*.json; do [ -e "$f" ] && cp "$f" checks/; done
    ours-env/bin/python scripts/ruggieri_code_check.py export-calibration --out calibration_inputs.npz
    their-env/bin/python scripts/ruggieri_code_check_theirs.py calibration --repo dir-uncertainty \
      --inputs calibration_inputs.npz --out "$out/calibration_theirs.json"
    ours-env/bin/python scripts/ruggieri_code_check.py summary \
      --checks checks --calibration-theirs "$out/calibration_theirs.json" --out "$out" \
      --regenerated-records "$records"
    cp checks/*.json "$out/cases/"
    cp "$OFFLINE" "$out/OFFLINE_CASES.json"
    { (cd checks && sha256sum ./*.json); (cd "$records" && sha256sum ./*.json)
      sha256sum "$OFFLINE" "$fields/SHA256SUMS" "$retry"; } > "$out/inputs.sha256"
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
