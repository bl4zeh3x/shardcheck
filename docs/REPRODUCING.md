# Reproduce the candidate

Run commands from the unpacked `shardcheck` directory. Test logs and JSON evidence are included. No external account or API token is required.

## Install and test without network

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --no-index dist/shardcheck-0.1.1-py3-none-any.whl
python -m unittest discover -s tests -v
python examples/demo.py
```

The suite includes the 29 named contract fixtures as subtests, generated identity/attempt combinations, XML edge cases, byte-preservation, actual runner reports and publisher staging. Counts of unittest methods, fixture scenarios and generated combinations are separate quantities.

## Reproduce comparisons

Optional evaluation dependencies require network access unless already cached. They are not used by ShardCheck at runtime. Bash 4+, jq and GNU coreutils are also needed for the shell baseline.

```bash
python -m pip install -r tools/evaluation-requirements.txt
python benchmarks/compare.py comparison-local.json
python benchmarks/performance.py performance-local.json
```

The comparison generates every fixture once and presents identical paths to all tools. It stores each tool's stdout, stderr, exit code and elapsed time, including mismatches. Baselines do not import product implementation code. The shared fixture generator is the evaluation input, not independent validation.

The merger baseline calls the actual `junitparser.cli.merge` function from pinned version 3.2.0, writes a merged file, recalculates counters and checks test failures. No reports returns exit 2. It deliberately has no expected-shard map because a conventional merger does not consume that contract. A separate minimal merger model is retained for transparency and a lower-overhead comparison.

The shell baseline implements identity, required attempt, duplicate, digest, counter, empty and selected XML validation using Bash/jq/coreutils plus an independent ElementTree adapter. This is a serious alternative, not pure POSIX shell. It matches the semantic fixture matrix. It is not claimed to match every parser-hardening rule; for example jq accepts duplicate JSON object keys and its numeric type differs from Python's. Do not deploy it on arbitrary hostile metadata without your own review.

The performance fixture contains 64 reports and exactly 100,000 testcase elements. Generation is excluded. Three interleaved warm-cache invocations per tool include process startup. Each invocation has a fresh measurement process using Linux `getrusage(RUSAGE_CHILDREN)` high-water RSS. This reports maximum process high-water RSS propagated through child waits, not the sum of concurrently running process memory. There is no isolated CPU allocation or statistical significance claim. All raw observations are retained. This benchmark is Linux-only.

Use Node 24 to reproduce the GitHub-style local integration cases. These generate real Node JUnit and simulate the GitHub metadata and artifact layout.

```bash
python benchmarks/workflow_cases.py workflow-cases-local.json
```

The optional Exevra comparison uses its pinned CLI in a separate npm directory. It copies identical report bytes into the input layout each tool expects and records all exits and diagnostics.

```bash
npm install --ignore-scripts --prefix /tmp/shardcheck-exevra @exevra-dev/cli@0.4.3
python benchmarks/exevra_cases.py \
  /tmp/shardcheck-exevra/node_modules/.bin/exevra exevra-local.json
```

## Recreate real-runner compatibility files

These sample tests intentionally fail and skip. Nonzero runner exits are expected. They do not indicate product-suite failures.

```bash
python -m pytest examples/test_runner_sample.py --junitxml=pytest-local.xml
node --test --test-reporter=junit examples/runner_sample.test.mjs > node-local.xml
```

Reference versions are pytest 8.3.5 and Node 24.22.1. Captured raw XML is under `tests/runner_reports`. It contains original timestamps, filenames and stack locations. Future regenerated files can differ without a semantic regression.

## Build from source

```bash
python -m pip install 'setuptools==84.2.1' 'wheel==0.48.0'
python tools/build.py
```

The same pins are in `pyproject.toml`. `tools/build.py` uses setuptools' standard build backend and a fixed SOURCE_DATE_EPOCH for repeatable wheel timestamps. Wheel bytes were compared across two builds of the same final source. The sdist contains source, tests, docs and evidence; its gzip container is not promised byte-reproducible. The release ZIP includes a Git bundle preserving actual local development commits.

To inspect history without a remote service

```bash
git clone ../history/shardcheck.bundle reviewed-history
```

Adjust the relative path for your extraction location. There are no remotes, tags claiming public releases, or fabricated commit dates.
