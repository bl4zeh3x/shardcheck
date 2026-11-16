"""Actual junitparser 3.2.0 merge operation plus an ordinary failing-test gate.

Unlike ShardCheck it receives no expected-shard contract. This is intentional:
merging available reports is useful but does not establish completeness.
"""
import json
from pathlib import Path
import sys
import tempfile
from junitparser import JUnitXml
from junitparser.cli import merge

try:
    paths = sorted(Path(sys.argv[2]).glob('*/report.xml'))
    if not paths:
        raise ValueError('no reports')
    with tempfile.TemporaryDirectory() as tmp:
        output = str(Path(tmp) / 'merged.xml')
        merge([str(p) for p in paths], output, None)
        result = JUnitXml.fromfile(output)
        result.update_statistics()
        counts = dict(tests=result.tests, failures=result.failures, errors=result.errors, skipped=result.skipped)
        print(json.dumps(counts, sort_keys=True))
        sys.exit(1 if result.failures or result.errors else 0)
except Exception as error:
    print(type(error).__name__ + ': ' + str(error), file=sys.stderr)
    sys.exit(2)
