# Release evaluation — 0.1.0rc1

This is the initial evaluation record. See [hosted validation](HOSTED_VALIDATION.md) for the later release evidence.

**Recommendation — keep this candidate private for now.** The implementation meets the tested local contract and the performance targets. Public release is not yet justified as a validated product. The careful shell preflight matches the semantic suite and gives useful diagnostics. Hosted rerun behavior, independent usability and demand remain unverified.

An explicitly experimental public preview could be considered after a hosted integration exercise and owner review, but it should make no superiority, production-readiness or adoption claims. For a small stable workflow, the shell solution may remain the better maintenance choice.

## Actual local evidence

- Clean virtual-environment wheel install and installed CLI demonstration succeeded on Linux, CPython 3.12.14.
- 24 unittest methods passed, including 29 named contract scenarios as subtests and 128 seeded identity/attempt combinations. These counts are separate; they must not be summed as independent validations.
- Generated XML from pytest 8.3.5 and Node 24.22.1 was parsed correctly, with one pass, one failure and one skip each.
- Check inputs remained byte-identical. Reversed directory enumeration produced identical JSON results, including generated multiple-old-attempt cases.
- Receipt creation refuses overwrite. Publisher staging excludes obsolete attempts and rejects post-validation digest changes.
- The 1-of-3 demonstration produces 10 observed passes but exits 2 with an unknown suite verdict. The complete counterpart has 30 passes.
- No hosted workflow, production trial, independent audit or external user feedback took place. No existing portfolio repository was audited or changed.

## Same-input baseline comparison

| Tool | Contract matches | Role |
|---|---:|---|
| shardcheck | 29/29 | Expected-set validator |
| shell_preflight | 29/29 | Bash/jq/coreutils + independent Python XML adapter |
| junitparser_merge | 10/29 | Actual junitparser 3.2.0 merge + ordinary failure gate |
| merge_model | 10/29 | Minimal available-report merger model |

These outcomes measure the declared ShardCheck contract. A merger is not designed to satisfy it, so its mismatches are not automatically defects. It remains useful for its original task. Both baseline source and every observed stdout/stderr/exit are included.

| Scenario | Expected | ShardCheck | Shell | junitparser | Simple merge |
|---|---:|---:|---:|---:|---:|
| complete | 0 | 0 | 0 | 0 | 0 |
| reported_failure | 1 | 1 | 1 | 1 | 1 |
| one_of_three | 2 | 2 | 2 | 0 | 0 |
| missing_first | 2 | 2 | 2 | 0 | 0 |
| missing_last | 2 | 2 | 2 | 0 | 0 |
| no_artifacts | 2 | 2 | 2 | 2 | 2 |
| partial_rerun | 0 | 0 | 0 | 0 | 0 |
| missing_retry | 2 | 2 | 2 | 0 | 0 |
| old_failure_replaced | 0 | 0 | 0 | 1 | 1 |
| carry_forward_failure | 1 | 1 | 1 | 1 | 1 |
| duplicate | 2 | 2 | 2 | 0 | 0 |
| conflicting_duplicate | 2 | 2 | 2 | 1 | 1 |
| wrong_commit | 2 | 2 | 2 | 0 | 0 |
| wrong_run | 2 | 2 | 2 | 0 | 0 |
| unexpected_shard | 2 | 2 | 2 | 0 | 0 |
| future_attempt | 2 | 2 | 2 | 0 | 0 |
| bad_hash | 2 | 2 | 2 | 0 | 0 |
| malformed_xml | 2 | 2 | 2 | 2 | 2 |
| truncated_xml | 2 | 2 | 2 | 2 | 2 |
| false_counters | 2 | 2 | 2 | 0 | 0 |
| empty | 2 | 2 | 2 | 0 | 0 |
| allowed_empty | 0 | 0 | 0 | 0 | 0 |
| skipped | 0 | 0 | 0 | 0 | 0 |
| nested_suites | 0 | 0 | 0 | 0 | 0 |
| entity | 2 | 2 | 2 | 0 | 0 |
| unsafe_path | 2 | 2 | 2 | 0 | 0 |
| missing_receipt | 2 | 2 | 2 | 0 | 0 |
| duplicate_manifest | 3 | 3 | 3 | 0 | 0 |
| unknown_manifest_field | 3 | 3 | 3 | 0 | 0 |

The shell preflight identifies missing shard and required attempt directly, such as `linux/3 expected attempt 2, found 0 artifacts`. ShardCheck additionally exposes structured selected/ignored identities, digests and counts. There has been no user study of which interface is easier.

Both require the same manifest, per-shard receipts and trusted attempt mapping. The shell has no package installation but requires Bash/jq/coreutils/Python and two maintained scripts. ShardCheck requires Python and one wheel. Neither has established lower total integration effort for real teams. Tests are self-authored, not independent acceptance.

## Performance on the reference machine

64 shards, 100,000 testcase elements. Three interleaved warm-cache invocations, process startup included. Maximum high-water process RSS is not aggregate concurrent memory. See raw observations in `evidence/performance.json` and the measurement script.

| Tool | Median seconds | Maximum peak RSS MiB | All exits 0 |
|---|---:|---:|---|
| shardcheck | 0.139 | 10.50 | True |
| junitparser_merge | 4.157 | 49.89 | True |
| merge_model | 0.088 | 10.50 | True |
| shell_preflight | 2.787 | 10.00 | True |

Reference CPU reported as AMD EPYC 9V45 96-Core Processor. Platform Linux-6.18.57-x86_64-with-glibc2.41. Shared container, no reserved CPU. The first-pass results are also retained in `evidence/performance-first-pass.json`; observed differences between passes reinforce that these are small local measurements, not universal ratios.

ShardCheck met the predeclared median-under-3-seconds and peak-under-128-MiB targets. The minimal merger was faster, and the shell had slightly lower peak RSS. The actual merger performs XML aggregation that ShardCheck does not, so its runtime comparison is not a feature-equivalent speed claim.

## Release gates and remaining work

| Gate | Status |
|---|---|
| Local correctness, install, demo, comparisons, target performance | Passed on stated environment |
| Independent manifest and explicit carry-forward model | Implemented and locally tested |
| Hosted GitHub full run, missing upload and partial rerun | Not executed |
| Windows/macOS and other supported Python versions | Not executed |
| Independent user preference over shell | Unknown |
| Package name ownership and production action pins | Pending |
| Public publication, release distribution, outreach | Not authorized or performed |

Next meaningful validation is the hosted recipe and a narrow user evaluation against the shell alternative, each under the relevant authorization. Do not add a dashboard, more formats or new infrastructure to conceal the missing evidence. If engineers prefer the shell workflow, retain the candidate as an honestly evaluated utility and stop expansion.

## Failures and changes preserved

Initial testing found that default XML namespace declarations escaped the intended namespace restriction. Enabling namespace-aware Expat tags fixed that behavior and retained the failing test log. Real Node output then revealed direct testcase children under testsuites; this documented producer shape was added with an actual captured regression file. The initial benchmark harness expected `/usr/bin/time`, unavailable in this runtime, and was replaced with a fresh Python resource-measurement process per invocation. No measurements from the failed harness were presented as results.

Checksums bind bytes, not provenance. A complete result does not prove execution, test inventory or authentic checkout. The security review documents this boundary and remaining risks.
