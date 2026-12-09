# ShardCheck

**Verify the expected CI shard set before trusting an aggregate test result.**

A report with 10 passing tests may represent one shard of a 30-test suite. ShardCheck checks the independently declared shard identities and required attempts, then reports evidence completeness separately from test outcomes.

This is **0.1.0rc4**, an installable private evaluation candidate. Linux checks and an AI-assisted usability exercise are documented. Hosted GitHub Actions and Windows execution remain unverified.

## Install and try

Python 3.11+ is required. The runtime uses only the standard library. Tested locally on CPython 3.12.14 and Linux. Use a maintained Python build with an up-to-date Expat parser.

From the unpacked candidate, without downloading runtime dependencies

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --no-index dist/shardcheck-0.1.0rc4-py3-none-any.whl
shardcheck --version
python examples/demo.py
```

The demonstration creates temporary fixtures, calls the installed CLI, and checks four results.

```text
Complete initial run                         COMPLETE 3/3, exit 0
One shard with 10 passing tests              INCOMPLETE 1/3, exit 2
Required retry absent, old report present    INCOMPLETE 2/3, exit 2
Retry arrives, other two shards reused       COMPLETE 3/3, exit 0
```

The original rc1 demonstration output is in [evidence/demo.txt](evidence/demo.txt). This example remains compatible with rc2.

## Use with your reports

Declare expectations from trusted CI configuration and job-attempt metadata. Never build the expected set by listing whichever reports arrived.

```json
{
  "version": 1,
  "run": "1234",
  "commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "shards": [
    {"shard": "linux/1", "attempt": 1, "allow_empty": false},
    {"shard": "linux/2", "attempt": 2, "allow_empty": false}
  ]
}
```

Each artifact directory contains exactly `report.xml` and `receipt.json`. Produce a receipt after the test runner closes the report. Creating a receipt never overwrites an existing one.

```bash
shardcheck receipt report/report.xml --run "$GITHUB_RUN_ID" \
  --commit "$GITHUB_SHA" --shard linux/2 --attempt "$GITHUB_RUN_ATTEMPT"
```

Collect artifacts into separate immediate subdirectories, then validate them.

```bash
shardcheck check expected.json artifacts
shardcheck check expected.json artifacts --json > result.json
```

The receipt contains schema version, run, full commit, shard, attempt and report SHA-256. It records caller-supplied metadata. The hash detects byte inconsistency; it does not authenticate the producer or prove execution.

| Exit | Meaning | Suite verdict |
|---|---|---|
| 0 | Complete evidence, no reported failing/error cases | `passed` |
| 1 | Complete evidence, reported failures or errors | `failed` |
| 2 | Missing, ambiguous or invalid evidence | `unknown` |
| 3 | Invalid configuration, invocation or inaccessible root | `unknown` |

Counts on incomplete results cover **only verified shards**. An all-skipped suite has no reported failures and returns 0. This is not evidence that tests executed. If that matters, add an independent execution or minimum-test-count policy.

## Partial reruns

The example explicitly permits shard 1 from attempt 1 and requires shard 2 from attempt 2. An old attempt-1 report for shard 2 is ignored and cannot replace its missing attempt-2 report. Identical duplicate receipts for an expected attempt are also rejected because they are ambiguous.

Whole-shard reruns only. A rerun containing only failed tests must not be represented as a complete replacement shard.

## Keep your existing publisher

Run ShardCheck as a required gate before the publisher. Use the installed staging command to pass only verified reports to that publisher. Otherwise the publisher may re-include ignored older attempts.

```bash
# After check exits 0 or 1, retaining the exit code for the final CI status
shardcheck stage result.json artifacts publishable
# Configure your existing publisher to read publishable/*.xml
```

The staging command rechecks report hashes and rejects incomplete results. It requires a new destination directory and removes partial output on failure. Use the staged reports only after the command succeeds. See [the integration guide](docs/INTEGRATION.md) for a runnable three-job recipe, missing-artifact and partial-rerun exercises, and authorization boundaries.

## Does it add value?

The carefully implemented Bash/jq/Python preflight matched ShardCheck on all 29 controlled semantic scenarios. It gives useful missing-shard diagnostics. For a stable small pipeline, that script can be a reasonable solution. ShardCheck offers a reusable versioned JSON interface, one Python runtime, bounded parsing and focused regression tests. These advantages have not been validated with users.

The actual `junitparser` 3.2.0 merger, with a conventional failure gate, matched 10 of those 29 contract outcomes. This is a difference in purpose, not evidence that a merger is defective. It does not receive an expected-shard contract. Keep report merging and publishing for their intended purposes.

See [evaluation](docs/EVALUATION.md) for all outcomes, measured costs, counterevidence and the release recommendation. No performance result represents production impact.

## Documentation

- [Correctness contract and input format](docs/CONTRACT.md)
- [Integration and troubleshooting](docs/INTEGRATION.md)
- [Security and reliability review](docs/SECURITY.md)
- [Reproduce tests, comparisons and builds](docs/REPRODUCING.md)
- [Sources and competitor scope](docs/RESEARCH.md)
- [Maintenance and contributions](CONTRIBUTING.md)

MIT license proposed for an eventual authorized public release. Authorship disclosure is in [CONTRIBUTING.md](CONTRIBUTING.md).

The [private validation guide](docs/PRIVATE_VALIDATION.md) covers the GitHub
`needs` adapter, a copyable publisher integration and the hosted rerun matrix.
