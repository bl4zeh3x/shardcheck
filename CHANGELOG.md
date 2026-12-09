# Changelog

## 0.1.0rc1 — 2026-11-16

Release candidate with exact per-shard attempt selection, explicit carry-forward, versioned receipts and JSON output, distinct evidence/test outcomes, constrained JUnit parsing, offline installation and publisher integration examples.

Local validation includes a 29-scenario comparative catalog, two real runner formats and the 64-shard/100,000-case performance fixture. No public or hosted release has occurred.

Development corrections retained in local history and evidence include namespace rejection and Node's direct-testcase-under-testsuites compatibility. Initial test failure logs are preserved.

## 0.1.0rc2 — validation candidate

- Add an offline GitHub `needs` adapter with explicit job-to-shard bindings and fail-closed attempt validation.
- Add controlled private-hosted scenarios and an independent shell integration comparator.
- Report publisher staging errors without Python tracebacks.

## 0.1.0rc3 — publisher integration candidate

- Install the publisher staging command with the CLI. Existing staging scripts remain compatible.
- Recheck selected report digests and remove partial staging output on a validation or write failure.
- Pin workflow actions to immutable revisions and fail the validation workflow when artifact download fails or the validator provides no exit status.

## 0.1.0rc4 — JSON validation

- Reject oversized integer literals before converting them. Malformed JSON returns the documented setup or evidence error without a traceback.
- Apply the same duplicate-key and nonfinite-number checks when reading a GitHub job context or staging result.

## 0.1.0

- Package the CLI, installable wheel, source distribution, integration example and documented evidence contract.
- Verify complete, failing, missing, cancelled and rerun scenarios on GitHub Actions, including rejection of a stale passing report.

## 0.1.1

- Simplify public documentation and release packaging. The CLI and evidence contract are unchanged.
