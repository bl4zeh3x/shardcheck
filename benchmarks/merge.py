"""Conventional available-report merger model, not a benchmark of a named vendor.

No expected-shard or receipt semantics. Merge all available well-formed reports.
"""
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

result = dict(tests=0, failures=0, errors=0, skipped=0)
try:
    reports = sorted(Path(sys.argv[2]).glob('*/report.xml'))
    if not reports:
        raise ValueError('no reports')
    for path in reports:
        root = ET.parse(path).getroot()
        for case in root.iter('testcase'):
            result['tests'] += 1
            tags = {child.tag for child in case}
            for tag, key in [('error', 'errors'), ('failure', 'failures'), ('skipped', 'skipped')]:
                if tag in tags:
                    result[key] += 1
                    break
    print(json.dumps(result, sort_keys=True))
    sys.exit(1 if result['failures'] or result['errors'] else 0)
except (ValueError, OSError, ET.ParseError) as error:
    print(str(error), file=sys.stderr)
    sys.exit(2)
