# Run the private validation

From the project checkout, install the release wheel into a fresh environment. The wheel has no runtime dependencies.

```bash
python3 -m venv .venv-review
. .venv-review/bin/activate
python -m pip install --no-index /path/to/shardcheck-0.1.0-py3-none-any.whl
python examples/demo.py
```

The demo walks through a complete run, a silent missing-report case, a missing retry with older evidence present, and a valid partial rerun. Expect exits 0, 2, 2 and 0 from the four checks. Exit 1 separately means complete evidence with test failures. Exit 3 means invalid setup.

## Adapt a workflow

Use explicit shard jobs or reusable workflow calls with unique job IDs. At the top of each producer, set a step output with `echo "attempt=$GITHUB_RUN_ATTEMPT" >> "$GITHUB_OUTPUT"` and expose it as the job and reusable workflow output. The producer creates the receipt after running the entire shard. It uploads one artifact per shard and attempt, with the XML and receipt together. Run the collector after all expected jobs, including failures, and download each report into its own directory.

```yaml
env:
  SHARDCHECK_NEEDS: ${{ toJSON(needs) }}
run: |
  set +e
  shardcheck github-manifest expected.json \
    --shard unit_job=unit --shard integration_job=integration
  code=$?
  if [ "$code" -ne 0 ]; then exit "$code"; fi
  shardcheck check expected.json artifacts --json > result.json
  code=$?
  set -e
  if [ "$code" -ge 2 ]; then cat result.json; exit "$code"; fi
  shardcheck stage result.json artifacts publishable
  # Invoke the existing publisher on publishable/*.xml here.
  exit "$code"
```

Use the fixed expected mapping from the workflow design. Do not populate it from artifacts. A cancelled or skipped dependency or unavailable attempt output fails setup. A failed job that still reports an attempt may supply complete failing-test evidence. The collector preserves the reported verdict and only stages the selected attempts. Treat any nonzero staging exit as failure and publish only after staging succeeds. Use a fresh working directory for each attempt or choose fresh output paths. The manifest command refuses to overwrite `expected.json`, and staging refuses to reuse `publishable`. For a local integration exercise, supply `GITHUB_RUN_ID` and `GITHUB_SHA` (the same run ID and full commit recorded in the receipts), as well as `SHARDCHECK_NEEDS`. GitHub Actions sets the first two automatically.

The following sample context represents a passing unit job retained from attempt 1 and a passing integration job rerun in attempt 2.

```bash
export GITHUB_RUN_ID=1234 GITHUB_SHA=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
export SHARDCHECK_NEEDS='{"unit_job":{"result":"success","outputs":{"attempt":"1"}},"integration_job":{"result":"success","outputs":{"attempt":"2"}}}'
shardcheck github-manifest expected.json --shard unit_job=unit --shard integration_job=integration
```

## Reproduce the local comparison

```bash
python -m unittest discover -s tests -v
python benchmarks/workflow_cases.py workflow-cases.json
```

The comparison needs Node 24, Bash, jq, GNU coreutils and Python. It creates actual JUnit with Node, feeds identical report directories to both validators, and supplies simulated GitHub job outputs. The shell path builds the manifest independently with jq and uses the existing careful preflight unchanged. It does not stage reports. Its text diagnostics and validation runtime include the original XML helper. Both extract expected attempt metadata with independently implemented adapters.

## Execute the hosted matrix

The checked-in `.github/workflows/shardcheck-validation*.yml` files exercise the same producer on hosted Ubuntu. Place the exact history in a private repository, verify remaining included Actions minutes and zero permitted overage, and verify access before dispatch. Normal attempts use four jobs and three-day artifact retention. The workflow pins the referenced actions to immutable commits. Review those revisions before adapting it to a production workflow.

| Operation | Expected result if GitHub retains outputs and artifacts |
|---|---|
| Dispatch `pass` | Three current shards, collector exit 0 |
| Re-run all jobs from `pass` | Three new attempts, previous artifacts ignored, collector exit 0 |
| Dispatch `failing` | All three reports, one reported failure, collector exit 1 |
| Dispatch `missing` | Shard 3 succeeds with no upload, collector exit 2 |
| Dispatch `repair`, then re-run failed jobs | First collector exit 1. Then shard 3 and collector rerun. Retain shard 1 and 2 evidence and use the new shard 3 report, exit 0 |
| Dispatch `stale`, then re-run failed jobs | First collector exit 1. The next shard 3 job runs but exits before uploading its new receipt, collector exit 2 despite the old report |
| Dispatch `stale-passing`, then re-run failed jobs | Shard 3 fails after uploading a passing report in attempt 1. On attempt 2 it exits before uploading the required receipt. The collector must reject the stale passing report and exit 2 |
| Dispatch `producer-failed` | Shard 3 fails before report creation, collector exit 2 if attempt output survives, otherwise exit 3 |
| Dispatch `wrong-run` and `wrong-commit` | Real upload of deliberately mislabeled input, collector exit 2. This tests rejection of simulated provenance mismatches |
| Dispatch `cancel`. Cancel the run when shard 3 is waiting in its producer | Record actual job and collector conclusions. The run must never be recorded as a passing gate. The collector may be cancelled too and may produce no validator result |

For each attempt retain the linked run, commit SHA, per-attempt jobs and artifact IDs. The workflow records trusted job context, download outcome, run artifact inventory, current job metadata, both exit codes, elapsed invocation times, and the selected publisher inputs when complete. Verify artifact identity and job membership independently with GitHub’s run/attempt UI or API. The run-level inventory includes older artifacts, so compare it with actual extracted directories and verified sources. A skipped collector after cancellation should be paired with a required check or platform policy that treats cancellation as non-passing.

Record all deviations before accepting the adapter for deployment. Actual run IDs, artifact IDs and conclusions are supplied by GitHub once hosted runs occur.
