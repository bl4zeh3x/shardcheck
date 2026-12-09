# Evidence contract v1

## Exact claim

Let E map each distinct expected shard ID to one required attempt and an empty-report policy. E, the run ID and full checkout commit come from trusted configuration. An accepted result means that each member of E has exactly one valid selected report, all selected identities match the manifest, the report bytes match their receipt digests, and every selected report conforms to the supported JUnit profile.

This is a consistency and coverage claim about the declared **report set**. It is not a claim that E includes all intended tests, that a runner executed them, that the declared code was checked out, or that artifacts came from an authenticated producer.

## Manifest and receipt schema

Manifests and receipts use UTF-8 JSON, with a maximum of 1 MiB per file and 16 MiB across receipt reads in one check. Duplicate keys, nonfinite constants, unknown fields and incorrect types are rejected. Schema version is the integer 1, not a boolean. Run and shard identifiers are 1–128 ASCII characters matching `[A-Za-z0-9][A-Za-z0-9._/:-]*`. They are logical labels, never paths. Commit is a lowercase full 40- or 64-hex digest, compared exactly. Attempts are integers from 1 through 2^31-1. The check uses the declared attempts exactly.

The manifest has exactly `version`, `run`, `commit`, `shards`. There are 1–4096 distinct expected shards. Each shard has exactly `shard`, `attempt`, `allow_empty`, with an explicit boolean empty policy. The README contains a complete example.

Each receipt has exactly these fields

```json
{
  "version": 1,
  "run": "1234",
  "commit": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "shard": "linux/1",
  "attempt": 1,
  "sha256": "0000000000000000000000000000000000000000000000000000000000000000"
}
```

The digest above is illustrative. Generate the real digest with `shardcheck receipt`.

The artifact root contains at most 8192 immediate artifact directories. Each contains exactly two files, `receipt.json` and `report.xml`. No recursive discovery or implicit path references. Symlinks and nonregular report/receipt files are rejected. Extra root files, missing files and extra artifact contents make evidence invalid.

## Selection rules

1. Validate every receipt schema. Reject wrong run, wrong commit and unexpected shard identities, including old attempts with these identity problems.
2. An attempt greater than the expected attempt is invalid. An earlier attempt with otherwise valid identity is listed as ignored. Its XML and digest binding are not checked because it contributes no evidence. Its fixed directory layout must still be present.
3. Exactly one artifact must match each expected attempt. Zero is missing. Two or more are ambiguous even if the bytes are identical. Ambiguous reports contribute no counts.
4. For selected reports, check the digest, supported XML structure, declared counters and empty policy. Failure means incomplete evidence.
5. The result is complete only if all expected shards verified and no artifact/report issue was found. A malformed unrelated receipt makes the overall result incomplete even when all expected reports are available. This conservative behavior avoids silently choosing among suspect input.
6. A complete set with failure/error cases exits 1. A complete set without them exits 0. Otherwise the suite verdict is unknown and exits 2. Invalid manifest, CLI arguments or root directory produce setup exit 3. There is no fallback to older evidence.

A manifest requiring attempts `[1,1,2]` is an explicit carry-forward policy. Do not simply require the latest global attempt for every shard. Equally, do not choose each shard's highest available artifact attempt. The latter hides absent reruns.

## Supported JUnit profile

UTF-8 XML, optionally with BOM. Root `testsuite` or `testsuites`. Suite nesting is supported. Direct `testcase` children under `testsuites` are supported for Node's reporter. Cases require a `name`. Properties, property, system-out and system-err are allowed at the documented structural positions in the parser.

Count outcomes from testcase child elements. An `error` outranks `failure`; repeated failure/error nodes count as one failed case. A case cannot combine skipped with failure/error. No failure/error/skipped child means a reported pass. Aggregate suite/root attributes `tests`, `failures`, `errors`, `skipped`, when supplied, must equal descendant-case counts. Tests with duplicate names are not deduplicated because repeated names can be legitimate.

Other attributes and text are treated as metadata. An attribute-only result dialect such as `status="failed"` needs a tested converter. Unknown and namespaced elements are rejected. Schema-location attributes are ignored. DTD and entity declarations are prohibited. Built-in XML escapes are allowed. No XML external resources are fetched.

Limits are 16 MiB per selected report, 256 MiB cumulative selected report bytes, XML depth 64 and 1,000,000 testcase elements per report. Size checks precede allocation. Event parsing retains no testcase tree, but one bounded report byte buffer and decoded string are present during parsing. This is not constant-memory streaming from disk.

Real local samples from pytest 8.3.5 and Node 24.22.1 each include passing, failing and skipped cases. Other dialects and versions are unverified. Encoding restrictions and strict counters intentionally reject some producer variants rather than silently interpret them.

## Output and determinism

JSON contains `version`, `complete`, `verdict`, `exit_code`, expected/verified shard counts, aggregate observed counts, selected reports (including source and digest), ignored older attempts and sorted issues. Setup errors have `version`, `complete=false`, `verdict=unknown`, `exit_code=3`, and `error`. Invalid CLI syntax writes an argparse diagnostic to stderr and exits 3.

Output has no clock values. Sorting is stable under directory enumeration changes. Renaming artifacts changes source labels, so byte-identical output across renamed input is not promised. Filesystem-origin error strings can vary across operating systems. Inputs must remain unchanged throughout checking and staging.
