"""Independent XML adapter for the Bash baseline. No ShardCheck imports.

ElementTree approach intentionally differs from ShardCheck's streaming parser.
Strict profile checks help avoid an artificially weak comparison baseline.
"""
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET


def counts(path):
    data = Path(path).read_bytes()
    if len(data) > 16 * 1024 * 1024:
        raise ValueError('report too large')
    text = data.decode('utf-8-sig')
    if '<!DOCTYPE' in text or '<!ENTITY' in text or '\x00' in text:
        raise ValueError('unsupported declarations or encoding')
    root = ET.fromstring(text)
    allowed = {None: {'testsuites', 'testsuite'}, 'testsuites': {'testsuite', 'testcase'},
               'testsuite': {'testsuite', 'testcase', 'properties', 'system-out', 'system-err'},
               'testcase': {'failure', 'error', 'skipped', 'properties', 'system-out', 'system-err'},
               'properties': {'property'}}

    def visit(node, parent=None, depth=0):
        if depth >= 64 or node.tag not in allowed.get(parent, set()):
            raise ValueError('unsupported XML structure')
        for child in node:
            visit(child, node.tag, depth + 1)
    visit(root)

    def tally(node):
        result = dict(tests=0, failures=0, errors=0, skipped=0)
        for case in node.iter('testcase'):
            if 'name' not in case.attrib:
                raise ValueError('missing test name')
            outcomes = {child.tag for child in case} & {'error', 'failure', 'skipped'}
            if 'skipped' in outcomes and len(outcomes) > 1:
                raise ValueError('conflicting test outcomes')
            result['tests'] += 1
            if 'error' in outcomes:
                result['errors'] += 1
            elif 'failure' in outcomes:
                result['failures'] += 1
            elif 'skipped' in outcomes:
                result['skipped'] += 1
        return result
    for node in root.iter():
        if node.tag in {'testsuite', 'testsuites'}:
            observed = tally(node)
            for field in observed:
                if field in node.attrib and int(node.attrib[field]) != observed[field]:
                    raise ValueError(field + ' counter mismatch')
    return tally(root)


if __name__ == '__main__':
    try:
        print(json.dumps(counts(sys.argv[1])))
    except (OSError, ValueError, ET.ParseError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(2)
