# Problem evidence and alternatives

Reviewed 2026-11-16. Public reports establish examples of failure modes, not market size, user demand, product adoption or endorsement.

| Source | Finding | Qualification |
|---|---|---|
| [Canary #1200](https://github.com/bop-clocktower/canary/issues/1200) | A partial three-shard run was interpreted downstream using only ten passing tests | Issue closed as completed on 2026-10-07. Controlled fixture reproduces the shape, not Canary's code. No endorsement or unresolved-defect claim. |
| [download-artifact #281](https://github.com/actions/download-artifact/issues/281) | A collector reportedly initially found 9 of 18 artifacts and found all after retry | Historical v4.1.1 issue, closed in 2024. No claim about current downloader behavior. |
| [GitHub rerun documentation](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs) | Partial reruns retain outputs of jobs outside the rerun | Supports explicit mixed-attempt expectations. Hosted demonstration still required. |
| [Playwright #33094](https://github.com/microsoft/playwright/issues/33094) | A request concerns combining full-run and failed-test-only rerun results | Adjacent need. Failed-test-only replacement is explicitly outside this candidate. |
| [dorny/test-reporter](https://github.com/dorny/test-reporter) | Publishes reports, exposes pass/fail counts, supports fail-on-empty | Reviewed README blob 50de34da4a70b1e697d7b71f3f16cf61fea44880. No documented expected per-shard attempt contract found in reviewed interface. Not a proof that every extension or configuration lacks it. |
| [upload-artifact](https://github.com/actions/upload-artifact) | Per-upload missing-file failure is configurable | Keep this useful producer safeguard. It does not by itself define the collector's expected set. |
| [junitparser](https://junitparser.readthedocs.io/en/latest/) | Provides XML merging and pass/fail verification | Actual 3.2.0 merge function evaluated on identical fixtures, with an ordinary test-verdict gate. |
| [publish-unit-test-result-action](https://github.com/EnricoMi/publish-unit-test-result-action) | Existing reporting integration | Documentation inspected as another alternative. No hosted action execution or exhaustive feature comparison. |

The missing-artifact pattern generalizes beyond one reporter because CI jobs, uploads and collectors can fail independently. JUnit is emitted by multiple runners. Both points support a portable preflight concept; they do not establish that teams will install another package.

The strongest competing implementation is the included careful shell preflight. It matches all 29 selected semantic cases and identifies missing expected attempts. This is substantive counterevidence to a uniqueness claim. ShardCheck's current differentiation is reusable packaging, a versioned machine-readable result, narrow documented semantics, bounded parser behavior and tests. Independent usability feedback is absent.

No original claim of global novelty is made. Existing platforms or repository-specific scripts may already provide equivalent guarantees. Public release should be judged against the real integration burden and user preference, not the comparative failure count of a merger designed for another task.
