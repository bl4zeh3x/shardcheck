# Security and reliability review

Review date 2026-11-16. Self-review and local adversarial tests, not an independent audit.

## Trust boundary

Trust the manifest's expected shard set, run, full commit, per-shard attempt and empty policy. Trust the orchestration that supplies receipt metadata, associates a job with its checkout, preserves outputs for unrerun jobs, and downloads the intended run's artifacts. Trust the installed CLI and Python runtime. Treat local check JSON as trusted output when staging publisher files.

A SHA-256 digest binds a receipt to report bytes for consistency. Anyone able to replace both can forge a passing result. There are no signatures, attestations, credentials, GitHub API calls or execution proofs. A malicious test can fabricate valid JUnit. A mistaken manifest can omit a shard. A subset rerun can masquerade as a whole shard if trusted orchestration labels it incorrectly. These are outside the guarantee.

Use a read-only token and a trusted workflow. Do not execute artifact contents. This sample uses manual workflow_dispatch in a private checkout; it does not recommend privilege escalation through pull_request_target or running untrusted checkout code with secrets. Pin reviewed action revisions before production use. Make the evidence check a required status check so that cancellation or skipping cannot appear as success.

## Controls and checks

| Risk | Control | Evidence or residual limit |
|---|---|---|
| Missing or stale report presented as complete | Independent expected map, exact identities and attempts | Missing/retry/carry-forward fixtures |
| Duplicate/conflicting reports | Reject selection ambiguity | Both identical and differing duplicates tested |
| Tampered bytes | SHA-256 match against caller-supplied receipt | Corrupted digest and post-check staging mutation tests |
| XML entity expansion or external references | Expat DTD/entity callbacks reject declarations | Internal and external entity fixtures |
| Unsupported XML silently parsed | Explicit structural allowlist, namespace rejection, counter reconciliation | Namespace regression and actual runner files |
| Memory or I/O exhaustion | Pre-read size caps, bounded directory collection, aggregate bytes, depth and testcase caps | Boundary tests; no general CPU-time guarantee |
| Path traversal and special files | No receipt-supplied paths; check path components, symlinks, regular-file mode | Symlink and FIFO tests |
| Races | Same read buffer is hashed and parsed; staging rehashes before writing | Quiescent local input tree required; no hostile concurrent-writer guarantee |
| Misleading downstream publisher | Stage only verified selected reports, preserve failing exit | Obsolete failing report excluded in integration test |
| Terminal injection | ASCII-safe rendering of identifiers, paths and errors | JSON uses escaping; report logs are not displayed |
| Accidental modifications | check is read-only; receipt uses exclusive create | Byte-identical input test and overwrite refusal |
| Forgotten maintenance | Small dependency-free runtime, fixed public schema | Maintainer still needed; no support SLA |

Hard links are not rejected. Root directory symlinks are rejected. The filesystem checks are not a race-proof sandbox and must not be advertised as one. Do not run against a directory actively controlled by a hostile writer. Use isolated CI workspaces and external job timeouts/resource limits for untrusted data. Filesystem ownership and authenticated artifact retrieval are orchestration responsibilities.

Python's XML documentation advises checking the linked Expat version for denial-of-service fixes. The reference runtime reported Expat 2.8.3. Other Python distributions may bundle different libraries. Keep the runtime patched. See https://docs.python.org/3/library/xml.html#xml-security.

## Known gaps

- Hosted workflow execution and Windows and macOS remain unverified. See the release candidate for tested Python versions.
- The recipe's GitHub retained-output behavior follows current documentation but has not been exercised in a hosted rerun.
- No hidden tests, independent security review, production artifacts or user trials.
- Only a focused JUnit profile. Unsupported vendor extensions may reject otherwise useful reports.
- No GitHub metadata authentication or automatic trusted attempt-map discovery.
- No proof of test inventory, execution, coverage, test semantics or absence of malicious code.
- Root setup errors use exit 3; invalid artifact data use exit 2. Both must fail the gate.

Recommendation is private evaluation first. Security assertions must remain limited to the controls above.

## rc2 GitHub adapter

The adapter reads a trusted `needs` context passed as an environment variable, maps caller-declared jobs to shards, requires valid attempt outputs, and rejects cancelled or skipped producers. GitHub environment run and commit values are trusted. Passing context through environment data avoids inserting values into shell syntax. Keep the GitHub workflow and its dependencies trusted and give the collector read access only. A failure result can carry evidence and is still subject to receipt, XML and completeness checks.

The adapter has no token or network dependency. The private evaluation workflow separately uses a read-only token to inventory artifacts and attempt jobs. This does not independently attest XML content, verify a job ran its entire suite, or resolve matrix job ID collisions. A job omitted from both `needs` and the declared mapping remains undetectable. Inventory is diagnostic, and a download failure leads to absent evidence or a failed workflow. Cancellation can stop the collector and prevent a verdict. Hosted workflow behavior remains unverified until the run matrix completes.

## rc3 report staging

The installed CLI stages reports from a trusted check result into a directory that must not exist. It checks selected digests again and removes the directory on a validation or write failure. Use isolated CI directories with exclusive access and start the publisher only after staging succeeds.
