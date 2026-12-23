#!/usr/bin/env bash
# Fetch AFIDs inputs for docs/afids_round_trip_protocol.md.
#   afids_fetch.sh DIR names    fiducial repository structure and empty
#                               placeholders named like the OpenNeuro T1w files
#   afids_fetch.sh DIR content  fiducial files and the T1w images themselves
set -euo pipefail
dir="$1"
mode="$2"
mkdir -p "$dir/openneuro"
# git-annex (used by datalad) needs a git identity to initialise the clone.
git config --global user.name >/dev/null || git config --global user.name "github-actions[bot]"
git config --global user.email >/dev/null \
  || git config --global user.email "41898282+github-actions[bot]@users.noreply.github.com"
if [ ! -d "$dir/afids-data" ]; then
  datalad clone https://github.com/afids/afids-data "$dir/afids-data"
  datalad get -r -n -d "$dir/afids-data" "$dir/afids-data" || true
fi
for ds in ds004471 ds004470; do
  if [ "$mode" = "names" ]; then
    aws s3 ls --no-sign-request --recursive "s3://openneuro.org/$ds/" \
      | awk '{print $4}' | grep -E '^ds[0-9]+/sub-[^/]+/anat/[^/]*T1w\.nii\.gz$' \
      | while read -r key; do mkdir -p "$dir/openneuro/$(dirname "$key")"; : > "$dir/openneuro/$key"; done
  else
    aws s3 sync --no-sign-request --only-show-errors "s3://openneuro.org/$ds" "$dir/openneuro/$ds" \
      --exclude "*" --include "sub-*/anat/*T1w.nii.gz"
    find "$dir/openneuro/$ds" -name '*T1w.nii.gz' -print0 | sort -z | xargs -0 sha256sum
  fi
done
if [ "$mode" = "content" ]; then
  # Only the mean (groundtruth) placements and the template file are needed.
  find "$dir/afids-data" -name '*.fcsv' -iname '*groundtruth*' -print0 \
    | xargs -0 -r -n 50 datalad get -d "$dir/afids-data" || true
  find "$dir/afids-data" -name '*.fcsv' -iname '*groundtruth*' -print0 | sort -z | xargs -0 -r sha256sum
fi
