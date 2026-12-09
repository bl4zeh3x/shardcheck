# Security and reliability review

Initial review 2026-11-16. Hardening review 2026-12-10. See [the production review](PRODUCTION_REVIEW.md) for changes and verification results.

## Trust boundary

Trust the manifest's expected shard set, run, full commit, per-shard attempt and empty policy. Trust the orchestration that supplies receipt metadata, associates a job with its checkout, preserves outputs for unrerun jobs, and downloads the intended run's artifacts. Trust the installed CLI and Python runtime. Treat local check JSON as trusted output when staging publisher files.

A SHA-256 digest binds a receipt to report bytes for consistency. Anyone able to replace both can forge a passing result. There are no signatures, attestations, credentials, GitHub API calls or execution proofs. A malicious test can fabricate valid JUnit. A mistaken manifest can omit a shard. A subset rerun can masquerade as a whole shard if trusted orchestration labels it incorrectly. These are outside the guarantee.

Use a read-only token and a trusted workflow. Do not execute artifact contents. This sample uses manual workflow_dispatch in a controlled checkout; it does not recommend privilege escalation through pull_request_target or running untrusted checkout code with secrets. Pin reviewed action revisions before production use. Make the evidence check a required status check so that cancellation or skipping cannot appear as success.

## Controls and checks

| Risk | Control | Evidence or residual limit |
|---|---|---|
| Missing or stale report presented as complete | Independent expected map, exact identities and attempts | Missing/retry/carry-forward fixtures |
| Duplicate/conflicting reports | Reject selection ambiguity | Both identical and differing duplicates tested |
| Tampered bytes | SHA-256 match against caller-supplied receipt | Corrupted digest and post-check staging mutation tests |
| XML entity expansion or external references | Expat DTD/entity callbacks reject declarations | Internal and external entity fixtures |
| Unsupported XML silently parsed | Explicit structural allowlist, rejection of namespaced elements, counter reconciliation | Namespace regression and actual runner files |
| Memory or I/O exhaustion | Per-file and aggregate receipt/report limits, 16 MiB stage JSON limit, bounded directory count, XML depth and testcase caps | Boundary tests, including malformed receipts charged to the byte budget |
| Path traversal and special files | Bound file type and size on the opened descriptor; request no final symlink following and nonblocking open where supported | Descriptor, symlink and FIFO regressions |
| Races | Hash and parse the same read buffer, rehash before staging, and create the destination exclusively | Quiescent local input tree required and one staging writer per destination |
| Misleading downstream publisher | Stage only verified selected reports, preserve failing exit | Obsolete failing report excluded in integration test |
| Terminal injection | ASCII-safe rendering of identifiers, paths and errors | JSON uses escaping; report logs are not displayed |
| Accidental modifications | check is read-only; receipt uses exclusive create | Byte-identical input test and overwrite refusal |
| Forgotten maintenance | Small dependency-free runtime, fixed public schema | Maintainer still needed; no support SLA |

Hard links are not rejected. Root directory symlinks are rejected. The filesystem checks are not a race-proof sandbox and must not be advertised as one. Do not run against a directory actively controlled by a hostile writer. Use isolated CI workspaces and external job timeouts/resource limits for untrusted data. Filesystem ownership and authenticated artifact retrieval are orchestration responsibilities.

Python's XML documentation advises checking the linked Expat version for denial-of-service fixes. The reference runtime reported Expat 2.8.3. Other Python distributions may bundle different libraries. Keep the runtime patched. See https://docs.python.org/3/library/xml.html#xml-security.

## Known gaps

- Windows and macOS remain unverified. The [hosted validation report](HOSTED_VALIDATION.md) describes the tested GitHub Actions environment.
- No hidden tests, independent security review, production artifacts or user trials.
- Only a focused JUnit profile. Unsupported vendor extensions may reject otherwise useful reports.
- No GitHub metadata authentication or automatic trusted attempt-map discovery.
- No proof of test inventory, execution, coverage, test semantics or absence of malicious code.
- Root setup errors use exit 3; invalid artifact data use exit 2. Both must fail the gate.

The checks above describe the tested security controls.

## rc2 GitHub adapter

The adapter reads a trusted `needs` context passed as an environment variable, maps caller-declared jobs to shards, requires valid attempt outputs, and rejects cancelled or skipped producers. GitHub environment run and commit values are trusted. Passing context through environment data avoids inserting values into shell syntax. Keep the GitHub workflow and its dependencies trusted and give the collector read access only. A failure result can carry evidence and is still subject to receipt, XML and completeness checks.

The adapter has no token or network dependency. The hosted validation workflow uses a read-only token to inventory artifacts and attempt jobs. This does not independently attest XML content, verify a job ran its entire suite, or resolve matrix job ID collisions. A job omitted from both `needs` and the declared mapping remains undetectable. Inventory is diagnostic, and a download failure leads to absent evidence or a failed workflow. Cancellation can stop the collector and prevent a verdict.

## rc3 report staging

The installed CLI stages reports from a trusted check result into a directory that must not exist. It checks selected digests again and removes the directory after a handled validation or write error. A forced process termination can leave a partial destination. Start the publisher only after staging succeeds, and use a fresh workspace or destination for a retry.
