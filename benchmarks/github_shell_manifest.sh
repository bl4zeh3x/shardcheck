#!/usr/bin/env bash
# Independent workflow-side attempt mapping for the shell comparison.
set -euo pipefail
manifest=$1
shift
export SHARDCHECK_NEEDS GITHUB_SHA GITHUB_RUN_ID
set -o noclobber
jq -ne --args '
  ($ENV.SHARDCHECK_NEEDS | fromjson) as $needs |
  [$ARGS.positional[] | split("=") |
    if length != 2 or any(.[]; length == 0) then error("expected JOB=SHARD") else . end
  ] as $bindings |
  if ($bindings | length) != ($bindings | map(.[0]) | unique | length)
    then error("duplicate job mapping") else . end |
  {version: 1, run: $ENV.GITHUB_RUN_ID, commit: $ENV.GITHUB_SHA,
   shards: [$bindings[] | . as [$job, $shard] | $needs[$job] as $record |
     if ($record.result != "success" and $record.result != "failure") then
       error("job \($job) cannot supply evidence (\($record.result))")
     elif ($record.outputs.attempt | type) != "string" or
          ($record.outputs.attempt | test("^[0-9]{1,10}$") | not) or
          ($record.outputs.attempt | tonumber) < 1 or
          ($record.outputs.attempt | tonumber) > 2147483647 then
       error("job \($job) has no valid attempt output")
     else {shard: $shard, attempt: ($record.outputs.attempt | tonumber), allow_empty: false}
     end]}
' -- "$@" > "$manifest"
