#!/usr/bin/env bash
# Repo-specific careful preflight. Requires Bash 4+, jq, GNU coreutils and Python 3.
# No ShardCheck code imports. Input metadata is trusted, as with the product.
set -euo pipefail
export LC_ALL=C
manifest=${1:?manifest required}
root=${2:?artifact directory required}
helper=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/xml_counts.py
bad=0
failed=0
error() { printf '%s\n' "$*" >&2; bad=1; }
if [[ ! -f "$manifest" || ! -d "$root" ]]; then exit 3; fi
# Schema checks reject unknown fields and duplicate slots; jq itself accepts duplicate JSON keys.
if ! jq -e '
  def id: type == "string" and test("^[A-Za-z0-9][A-Za-z0-9._/:-]{0,127}$");
  keys == ["commit","run","shards","version"] and .version == 1 and
  (.run|id) and (.commit|type == "string" and test("^([a-f0-9]{40}|[a-f0-9]{64})$")) and
  (.shards|type == "array" and length > 0 and length <= 4096) and
  all(.shards[]; keys == ["allow_empty","attempt","shard"] and
      (.shard|id) and (.attempt|type == "number" and floor == . and . > 0 and . <= 2147483647) and
      (.allow_empty|type == "boolean")) and
  (([.shards[].shard]|unique|length) == (.shards|length))
' "$manifest" >/dev/null; then exit 3; fi
run=$(jq -r .run "$manifest")
commit=$(jq -r .commit "$manifest")
declare -A wanted empty seen paths
while IFS=$'\t' read -r slot attempt permit; do
  wanted[$slot]=$attempt
  empty[$slot]=$permit
  seen[$slot]=0
done < <(jq -r '.shards[]|[.shard,.attempt,.allow_empty]|@tsv' "$manifest")
shopt -s nullglob dotglob
for dir in "$root"/*; do
  if [[ ! -d "$dir" || -L "$dir" ]]; then error "invalid artifact $dir"; continue; fi
  children=("$dir"/*)
  if [[ ${#children[@]} != 2 || ! -f "$dir/receipt.json" || ! -f "$dir/report.xml" || -L "$dir/receipt.json" || -L "$dir/report.xml" ]]; then
    error "invalid layout $dir"; continue
  fi
  receipt="$dir/receipt.json"
  if [[ $(stat -c %s "$receipt") -gt 1048576 ]]; then error "large receipt $dir"; continue; fi
  if ! jq -e '
    keys == ["attempt","commit","run","sha256","shard","version"] and .version == 1 and
    (.shard|type == "string" and test("^[A-Za-z0-9][A-Za-z0-9._/:-]{0,127}$")) and
    (.attempt|type == "number" and floor == . and . > 0) and
    (.sha256|type == "string" and test("^[a-f0-9]{64}$"))
  ' "$receipt" >/dev/null; then error "invalid receipt $dir"; continue; fi
  slot=$(jq -r .shard "$receipt")
  attempt=$(jq -r .attempt "$receipt")
  if [[ $(jq -r .run "$receipt") != "$run" || $(jq -r .commit "$receipt") != "$commit" ]]; then error "wrong identity $slot $dir"; continue; fi
  if [[ ! -v "wanted[$slot]" ]]; then error "unexpected shard $slot"; continue; fi
  if (( attempt > wanted[$slot] )); then error "future attempt $slot $attempt"; continue; fi
  if (( attempt < wanted[$slot] )); then printf 'Ignored earlier attempt %s for %s\n' "$attempt" "$slot"; continue; fi
  seen[$slot]=$((seen[$slot] + 1))
  paths[$slot]=$dir
 done
bytes=0
for slot in "${!wanted[@]}"; do
  if (( seen[$slot] != 1 )); then error "$slot expected attempt ${wanted[$slot]}, found ${seen[$slot]} artifacts"; continue; fi
  dir=${paths[$slot]}
  size=$(stat -c %s "$dir/report.xml")
  bytes=$((bytes + size))
  if (( size > 16777216 || bytes > 268435456 )); then error "size limit $slot"; continue; fi
  actual=$(sha256sum "$dir/report.xml")
  actual=${actual%% *}
  if [[ "$actual" != "$(jq -r .sha256 "$dir/receipt.json")" ]]; then error "hash mismatch $slot"; continue; fi
  if ! counts=$(python3 "$helper" "$dir/report.xml"); then error "invalid XML $slot"; continue; fi
  if [[ $(jq .tests <<<"$counts") == 0 && ${empty[$slot]} != true ]]; then error "empty report $slot"; continue; fi
  if [[ $(jq '.failures + .errors > 0' <<<"$counts") == true ]]; then failed=1; fi
done
if (( bad )); then exit 2; fi
printf 'COMPLETE, failing tests=%s\n' "$failed"
exit "$failed"
