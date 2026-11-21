# Integration without replacing the report publisher

## Local exercise

Install the supplied wheel and run `python examples/demo.py`. The four scenarios are a complete initial run, the published issue's one-of-three shape, a missing required retry despite an older passing report, and valid explicit carry-forward. This reproduces the general failure mode in controlled data. It does not run Canary code or assert an unresolved Canary bug.

The fuller `tests/fixtures.py` catalog and comparison harness reproduce malformed evidence and failing-test cases. `python benchmarks/compare.py` requires the optional evaluation dependencies described in REPRODUCING.md.

## Original rc1 GitHub Actions recipe

For the rc2 adapter, full workflow files and validation matrix, use [the private validation guide](PRIVATE_VALIDATION.md).

The two YAML files are a realistic **unexecuted hosted recipe**. Local helper behavior and fixture selection are tested. Deployment/publication have not been authorized or attempted.

1. In a private evaluation checkout, place the supplied wheel at `vendor/shardcheck-0.1.0rc1-py3-none-any.whl`.
2. Copy `examples/github-actions.yml` to `.github/workflows/shardcheck-demo.yml` and `examples/shard-job.yml` to `.github/workflows/shard-job.yml`. Keep the example Python/Node files available at their current paths.
3. After authorization for hosted use, manually dispatch the workflow. It runs three explicit jobs calling one reusable job. Replace the ten-case demonstration runner with your actual whole-shard command when adapting it.
4. Each shard exposes its current `GITHUB_RUN_ATTEMPT` before testing, writes its JUnit, creates a receipt, and uploads a uniquely named artifact including run, shard and attempt. A test failure still allows evidence upload. Missing/incomplete reports remain invalid.
5. The collector gets each job's attempt output through `needs`. GitHub documents that jobs outside a partial rerun retain outputs from their previous attempt. Thus a rerun of shard 3 should produce expected attempts `[1,1,2]`. Missing output causes manifest creation to fail. There is deliberately no fallback from available artifacts.
6. Download matching artifacts into separate directories. `merge-multiple: false` matters because report filenames are identical. Check completeness, stage only selected reports, run your existing publisher on `publishable/*.xml`, then propagate a complete failing-test exit.

Explicit jobs avoid the ambiguity of a single shared matrix output, where multiple shards can overwrite one output name. Large matrices need a trusted per-slot metadata source or an explicit upstream execution plan. v0.1 does not solve that automatically. Run ID is assumed unique within the selected workflow/account scope; the CLI does not independently verify repository identity.

For a hosted partial-rerun exercise, rerun one shard job with dependents and inspect its newly produced attempt alongside retained outputs. For a missing-artifact exercise, withhold a shard's upload in a disposable branch. A collector-only rerun should keep all shard attempts at their original values. Validate all three exercises before depending on this recipe in production. No hosted results are claimed here.

The recipe uses no write permission or repository publishing. If your existing publisher creates GitHub checks, its separate permissions must be reviewed by you. An artifact listing and downloaded content are not authenticated by ShardCheck. Supply them through your trusted CI mechanism.

## Failure handling

- Exit 2 with a missing attempt means recover the specified artifact or rerun the whole shard. Do not loosen the manifest merely to pass.
- Exit 1 means evidence is complete and tests failed. Publish the selected files, then preserve the failing status.
- Exit 3 means fix the invocation or expected contract. Do not treat it as an empty passing suite.
- A wrong run/commit or future attempt usually means collection mixed unrelated artifacts. Isolate the intended run.
- Duplicate evidence should be fixed in collection. The CLI will not pick a winner based on filename or time.
- Empty shards must be intentionally declared with `allow_empty=true`. Prefer correcting accidental empty discovery.
- Unsupported XML needs an explicit tested conversion or parser change. Do not suppress errors.

## Overhead and alternatives

Both the shell preflight and ShardCheck need an independent manifest plus receipts. ShardCheck does not eliminate this orchestration cost. The product needs one Python installation and one package. The reference shell baseline needs Bash, jq, coreutils, Python and its XML helper. Its missing-attempt diagnostics are already useful, and for a fixed small workflow maintaining that script may be simpler than adopting another package.

GitHub upload `if-no-files-found: error`, reporter `fail-on-empty`, ordinary test exit status and report publishing all remain useful. The extra gate checks the expected set and attempt policy across jobs. Native platforms with an already-correct completeness contract may not need it.
