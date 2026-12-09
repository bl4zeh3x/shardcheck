# Production readiness review

The best fit is a pipeline that publishes JUnit as a suite result, allows whole-job partial reruns, and needs a reusable gate across several workflows. ShardCheck makes missing, stale or ambiguous evidence visible before publication. A job that already gates on the same inputs can keep its existing check.

## Architecture and changes

The adapter converts trusted GitHub job outputs into the same manifest accepted by the CI-neutral checker. The checker selects exact attempts before parsing reports, reads only one report per selected shard, hashes the bytes it parses, and keeps evidence completeness separate from the test verdict. The publisher adapter takes a trusted check result and stages the selected bytes for an existing publisher. Each phase has a separate failure mode.

| Finding | Change | Validation |
|---|---|---|
| A file was checked by path before it was opened. The path check alone could not describe the opened file. | Inspect the opened descriptor before reading. Use nonblocking and no-final-symlink flags where available. | Descriptor size regression, existing symlink/FIFO checks, and unchanged input checks. Parent directories still require isolation. |
| Per-receipt limits allowed excessive cumulative JSON parsing across the artifact set. | Cap reads at 16 MiB across receipts, charging bytes before parsing even if a receipt is malformed. | A malformed first receipt consumes budget and later evidence fails closed. |
| Staging trusted the input source but accepted unbounded result JSON, coercible metadata and repeated sources. | Use bounded regular-file reads, enforce exact version/count/exit types, reject repeated sources, and apply the aggregate report cap again during staging. | Oversize result and report, wrong-type and duplicate-source regressions. Existing post-check mutation and failing-report cases also pass. |
| Concurrent staging needed an explicit ownership check. | Keep exclusive directory creation and clean up handled failures from the invocation that owns it. | Four concurrent attempts share one destination. Exactly one succeeds and its three generated files survive. |
| The GitHub adapter could accept a producer attempt after the collector attempt. | When GitHub provides the current attempt, reject future producer attempts and retain valid earlier outputs. | Future output returns setup exit 3. Retained jobs still use their prior attempts. The shell comparator applies the same check. |
| Nested suites updated every ancestor for every testcase. | Update the innermost suite per testcase and roll counts up when each child closes. | Mixed outcomes in nested suites are counted correctly, and an inconsistent child counter still fails. |
| The integration example required manually vending the wheel and could try an upload after receipt generation failed. | Pin the released wheel by URL and SHA-256, explain the offline option, and upload only after a receipt succeeds. Add clean-wheel CI on three Python versions. | Package installation, installed CLI demonstration, workflow lint and the local workflow matrix. |

The version 1 manifest, receipt and result schemas are unchanged. The released v0.1.1 wheel and the branch wheel produced byte-for-byte identical check JSON and identical exit status on all 29 existing contract fixtures. New failures cover inputs outside those existing cases. The 128 generated attempt-selection combinations remain part of the suite.

## Alternatives

| Approach | What it covers | Where it fits |
|---|---|---|
| [Exevra](https://exevra.github.io/exevra/guides/matrix-aggregation/) | An explicit required shard layout, nonempty execution, and reviewed test count/identity policies. | Stronger when the question is whether the set of tests changed. The collector supplies the directory contents. An attempt-aware collector can enforce freshness before aggregation. |
| [Rstest](https://rstest.rs/guide/basic/cli) | JavaScript runner sharding, JUnit, and runner-native blob merging. | Appropriate for teams already on Rstest. Its documented merge accepts a directory of its own blobs, so it was reviewed as a runner feature rather than benchmarked against arbitrary JUnit inputs. |
| [junitparser](https://junitparser.readthedocs.io/en/stable/index.html#command-line) | Parse, merge or check failures in JUnit reports supplied to it. | Useful downstream of a trusted selection gate. The tested conventional merger had no expected shard inventory. |
| [CircleCI failed-test reruns](https://circleci.com/docs/guides/test/rerun-failed-tests/) | Re-run only a subset of failed tests. | Keep the platform's rerun model. ShardCheck's replacement policy requires a whole shard. |
| Careful shell preflight | The same expected set, attempt and receipt checks, with a separate XML helper. | Match the contract with an existing Bash/jq/Python stack. One product wheel is easier to share across workflows when the alternative is maintaining several copies of the preflight. |

### Exevra 0.4.3, identical JUnit bytes

Each scenario presents the same selected XML bytes in each documented layout. ShardCheck additionally receives the original candidate artifacts and their receipt metadata. The Exevra fixture creates a known-good baseline and sets `identity: enforce`. Its exits refer to its integrity policy, while ShardCheck's exit 2 means incomplete evidence. See [the reproducer](REPRODUCING.md).

| Scenario | ShardCheck | Exevra |
|---|---:|---:|
| Complete and valid partial rerun | 0 | 0 |
| Missing shard | 2 | 1 |
| Prior passing report in the required retry's slot | 2 | 0 |
| Collector withholds that old report using attempt-aware selection | 2 | 1 |
| Mismatched run metadata | 2 | 0 |
| Report bytes differ from receipt but represent the same XML outcomes | 2 | 0 |
| All tests in one shard skipped | 0 | 1 |
| Test identity changed at the same count | 0 | 1 |

These results expose complementary checks. ShardCheck trusts the declared tests and reports their outcomes. Exevra can reject evidence that has the correct shard membership but no executed tests or an unexpected inventory change.

## Verification and measurements

- 40 unittest methods passed from installed wheels on Linux CPython 3.11.18, 3.12.16 and 3.13.5. The demo showed 10 passing tests with only one of three shards and exited 2. With the missing reports supplied, it exited 0.
- The pre-existing semantic comparison scored 29/29 for ShardCheck and the careful shell preflight. The actual junitparser 3.2.0 merge plus test-failure gate and the minimal merger each matched 10/29. They do different work.
- Both preflight paths matched 14/14 generated-Node workflow cases. These include correct carry-forward, stale passing evidence, collector-only and full reruns, and missing, cancelled or inconsistent producer metadata. Provider metadata is simulated in these cases. The new [hosted package CI run](https://github.com/bl4zeh3x/shardcheck/actions/runs/48429417606) passed; it runs that same integration matrix on the hosted runner. Prior [hosted workflow evidence](HOSTED_VALIDATION.md) remains attached to the tested release revisions.

The following measurements use 100,000 testcases across 64 reports on a shared Linux worker, Python 3.12.16. Three warm invocations include process startup for each tool. Peak RSS is the largest observed process high-water mark. The v0.1.1 figures are a same-session rerun, separate from the original recorded benchmark.

| Tool | Median s | Peak MiB |
|---|---:|---:|
| ShardCheck branch | 0.138 | 10.38 |
| ShardCheck v0.1.1 released wheel | 0.171 | 11.25 |
| Careful shell preflight | 3.396 | 10.00 |
| junitparser merge and verdict | 6.226 | 49.93 |
| Minimal merger model | 0.113 | 10.50 |

The shell matched correctness and had slightly lower measured peak memory. The minimal merger was faster. Process launch overhead makes the reference shell preflight slower on the 64-report fixture. These samples do not predict savings in a pipeline dominated by test execution or artifact transfer.

The [measurement record](../evidence/production-readiness.json) includes every timing sample, integration outcome and Exevra diagnostic.

## Recommendation

Use ShardCheck when whole-shard reruns and a shared, machine-readable evidence gate are recurring requirements. It offers no measured adoption advantage for a small workflow with an already-correct shell check, and it still needs explicit expected shards and trusted metadata. Dynamic matrix planning, failed-test-only reruns, broader JUnit compatibility, cross-platform testing and independent production use remain unverified or outside the supported model. The staging command expects an isolated destination and a publisher that starts only after it succeeds. Review the [trust boundary](SECURITY.md) before using the gate to protect a release.
