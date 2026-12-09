"""Version 1 evidence contract. No network, execution, or provenance attestation."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import stat
from xml.parsers import expat

MAX_JSON = 1 << 20
MAX_RECEIPTS_TOTAL = 16 << 20
MAX_REPORT = 16 << 20
MAX_TOTAL = 256 << 20
MAX_SHARDS = 4096
MAX_ARTIFACTS = 8192
MAX_DEPTH = 64
MAX_TESTS = 1_000_000
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/:-]{0,127}\Z")
COMMIT = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})\Z")
DIGEST = re.compile(r"[a-f0-9]{64}\Z")


class Invalid(ValueError):
    """Invalid configuration, receipt, report, or filesystem evidence."""


def require(condition, message):
    if not condition:
        raise Invalid(message)


def fields(value, names):
    require(isinstance(value, dict) and set(value) == set(names),
            "expected exactly these fields: " + ", ".join(sorted(names)))


def integer(value):
    return type(value) is int and 1 <= value <= 2**31 - 1


def identity(value):
    require(isinstance(value['run'], str) and ID.fullmatch(value['run']), 'invalid run')
    require(isinstance(value['commit'], str) and COMMIT.fullmatch(value['commit']), 'invalid full commit')


def shard(value):
    require(isinstance(value['shard'], str) and ID.fullmatch(value['shard']), 'invalid shard ID')
    require(integer(value['attempt']), 'attempt must be a positive integer')


def no_links(path: Path):
    """Check components without resolving away symlinks; input tree must be quiescent."""
    path = Path(os.path.abspath(path))
    for component in [*reversed(path.parents), path]:
        require(not component.is_symlink(), 'symlink paths are not supported')
    return path


def read_bytes(path: Path, limit: int):
    path = no_links(path)
    require(stat.S_ISREG(path.stat().st_mode), 'expected a regular file')

    def open_regular(filename, flags):
        return os.open(filename, flags | getattr(os, 'O_NOFOLLOW', 0) |
                       getattr(os, 'O_NONBLOCK', 0))

    with open(path, 'rb', opener=open_regular) as stream:
        metadata = os.fstat(stream.fileno())
        require(stat.S_ISREG(metadata.st_mode), 'expected a regular file')
        require(metadata.st_size <= limit, f'file exceeds {limit} byte limit')
        content = stream.read(limit + 1)
    require(len(content) <= limit, f'file exceeds {limit} byte limit')
    return content


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, f'duplicate JSON key {key!r}')
        obj[key] = value
    return obj


def json_integer(value):
    require(len(value.removeprefix('-')) <= 20, 'JSON integer exceeds 20 digits')
    return int(value)


def reject_constant(_):
    raise Invalid('nonfinite JSON number')


def parse_json(text, message='invalid UTF-8 JSON'):
    try:
        return json.loads(text, object_pairs_hook=unique_object,
                          parse_int=json_integer, parse_constant=reject_constant)
    except (json.JSONDecodeError, RecursionError) as error:
        raise Invalid(message) from error


def decode_json(content, message='invalid UTF-8 JSON'):
    try:
        text = content.decode('utf-8')
    except UnicodeError as error:
        raise Invalid(message) from error
    return parse_json(text, message)


def load_json(path):
    return decode_json(read_bytes(path, MAX_JSON))


def manifest(path):
    return validate_manifest(load_json(path))


def validate_manifest(value):
    fields(value, ['version', 'run', 'commit', 'shards'])
    require(type(value['version']) is int and value['version'] == 1, 'unsupported manifest version')
    identity(value)
    require(isinstance(value['shards'], list) and 1 <= len(value['shards']) <= MAX_SHARDS,
            'manifest must declare 1..4096 shards')
    expected = {}
    for item in value['shards']:
        fields(item, ['shard', 'attempt', 'allow_empty'])
        shard(item)
        require(type(item['allow_empty']) is bool, 'allow_empty must be boolean')
        require(item['shard'] not in expected, 'duplicate expected shard')
        expected[item['shard']] = item
    return value, expected


def parse_receipt(content):
    value = decode_json(content)
    fields(value, ['version', 'run', 'commit', 'shard', 'attempt', 'sha256'])
    require(type(value['version']) is int and value['version'] == 1, 'unsupported receipt version')
    identity(value)
    shard(value)
    require(isinstance(value['sha256'], str) and DIGEST.fullmatch(value['sha256']), 'invalid sha256')
    return value


def junit(data: bytes):
    """Count testcase outcomes, reconcile declared counters, reject unsupported XML.

    Event parsing keeps no testcase tree. Suites aggregate descendant cases.
    UTF-8 only, with no DTD/entities, namespaced elements, or vendor extension elements.
    """
    try:
        text = data.decode('utf-8-sig')
    except UnicodeError as error:
        raise Invalid('JUnit must be UTF-8') from error
    require('\x00' not in text, 'JUnit must be UTF-8 without NUL')
    parser = expat.ParserCreate(namespace_separator='}')
    stack, suites = [], []
    totals = dict(tests=0, failures=0, errors=0, skipped=0)
    current = None
    allowed = {
        None: {'testsuite', 'testsuites'},
        'testsuites': {'testsuite', 'testcase'},
        'testsuite': {'testsuite', 'testcase', 'properties', 'system-out', 'system-err'},
        'testcase': {'failure', 'error', 'skipped', 'system-out', 'system-err', 'properties'},
        'properties': {'property'},
    }

    def start(tag, attrs):
        nonlocal current
        parent = stack[-1] if stack else None
        if tag not in allowed.get(parent, ()):
            raise Invalid(f'unsupported JUnit element {tag!r} inside {parent!r}')
        require(len(stack) < MAX_DEPTH, 'XML depth limit exceeded')
        stack.append(tag)
        if tag in {'testsuite', 'testsuites'}:
            counters = {}
            for name in totals:
                if name in attrs:
                    require(re.fullmatch(r'[0-9]{1,10}', attrs[name]), f'invalid {name} counter')
                    counters[name] = int(attrs[name])
            suites.append((counters, dict.fromkeys(totals, 0)))
        elif tag == 'testcase':
            require('name' in attrs, 'testcase missing name')
            current = None
        elif tag in {'failure', 'error', 'skipped'}:
            # Multiple failure/error nodes are valid in some producers. A case is
            # failed once, with error taking precedence; skipped + failure is invalid.
            outcome = {'failure': 'failures', 'error': 'errors', 'skipped': 'skipped'}[tag]
            require(not (current == 'skipped' and outcome != 'skipped') and
                    not (outcome == 'skipped' and current in {'errors', 'failures'}),
                    'testcase mixes skipped and failing outcomes')
            current = 'errors' if 'errors' in (current, outcome) else outcome

    def end(tag):
        if tag == 'testcase':
            totals['tests'] += 1
            require(totals['tests'] <= MAX_TESTS, 'testcase limit exceeded')
            if current:
                totals[current] += 1
            counts = suites[-1][1]
            counts['tests'] += 1
            if current:
                counts[current] += 1
        elif tag in {'testsuite', 'testsuites'}:
            declared, observed = suites.pop()
            for key, count in declared.items():
                require(observed[key] == count,
                        f'{key} counter mismatch: declared {count}, observed {observed[key]}')
            if suites:
                parent_counts = suites[-1][1]
                for key, count in observed.items():
                    parent_counts[key] += count
        stack.pop()

    def forbidden(*_):
        raise Invalid('DTD and entity declarations are forbidden')

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.StartDoctypeDeclHandler = forbidden
    parser.EntityDeclHandler = forbidden
    parser.ExternalEntityRefHandler = forbidden
    parser.XmlDeclHandler = lambda version, encoding, standalone: require(
        encoding is None or encoding.lower().replace('-', '') == 'utf8', 'only UTF-8 XML is supported')
    try:
        parser.Parse(text, True)
    except expat.ExpatError as error:
        raise Invalid(f'malformed XML at line {error.lineno}') from error
    totals['passed'] = totals['tests'] - totals['failures'] - totals['errors'] - totals['skipped']
    return totals


def entries(path, limit):
    path = no_links(path)
    require(path.is_dir(), 'expected a directory')
    result = []
    with os.scandir(path) as iterator:
        for entry in iterator:
            require(len(result) < limit, f'directory exceeds {limit} entries')
            result.append(Path(entry.path))
    return sorted(result, key=lambda p: p.name)


def check(manifest_path: Path, artifacts: Path):
    config, expected = manifest(manifest_path)
    # Root errors are invocation/setup errors; individual artifacts are evidence errors.
    candidates = entries(artifacts, MAX_ARTIFACTS)
    issues, ignored, records = [], [], {key: [] for key in expected}
    remaining_receipts = MAX_RECEIPTS_TOTAL
    total_bytes = 0

    def issue(code, source, message, shard_id=None):
        issues.append(dict(code=code, source=source, shard=shard_id, message=message))

    for directory in candidates:
        slot = None
        try:
            names = {p.name for p in entries(directory, 2)}
            require(names == {'receipt.json', 'report.xml'}, 'artifact must contain only receipt.json and report.xml')
            data = read_bytes(directory / 'receipt.json', min(MAX_JSON, remaining_receipts))
            remaining_receipts -= len(data)
            rec = parse_receipt(data)
            slot = rec['shard']
            require(rec['run'] == config['run'], 'workflow run mismatch')
            require(rec['commit'] == config['commit'], 'commit mismatch')
            require(slot in expected, 'unexpected shard')
            target = expected[slot]['attempt']
            require(rec['attempt'] <= target, f'unexpected future attempt {rec["attempt"]}, expected {target}')
            if rec['attempt'] < target:
                ignored.append(dict(source=directory.name, shard=slot, attempt=rec['attempt']))
                continue
            records[slot].append((directory, rec))
        except (Invalid, OSError) as error:
            issue('invalid_artifact', directory.name, str(error), slot)

    verified, totals = [], dict(tests=0, passed=0, failures=0, errors=0, skipped=0)
    for slot, requirement in sorted(expected.items()):
        matches = records[slot]
        attempt = requirement['attempt']
        if len(matches) != 1:
            issue('missing' if not matches else 'duplicate', None,
                  f'expected exactly one artifact for attempt {attempt}, found {len(matches)}', slot)
            continue
        directory, rec = matches[0]
        try:
            data = read_bytes(directory / 'report.xml', min(MAX_REPORT, max(0, MAX_TOTAL - total_bytes)))
            total_bytes += len(data)
            require(total_bytes <= MAX_TOTAL, 'total report byte limit exceeded')
            require(hashlib.sha256(data).hexdigest() == rec['sha256'], 'report sha256 mismatch')
            counts = junit(data)
            require(counts['tests'] > 0 or requirement['allow_empty'], 'empty report not permitted')
            verified.append(dict(shard=slot, attempt=attempt, source=directory.name, sha256=rec['sha256'], counts=counts))
            for key in totals:
                totals[key] += counts[key]
        except (Invalid, OSError) as error:
            issue('invalid_report', directory.name, str(error), slot)
    complete = not issues
    failed = bool(totals['failures'] or totals['errors'])
    return dict(version=1, complete=complete,
                verdict=('failed' if failed else 'passed') if complete else 'unknown',
                exit_code=(1 if failed else 0) if complete else 2,
                expected_shards=len(expected), verified_shards=len(verified),
                counts=totals, verified=verified, ignored=sorted(ignored, key=lambda x: (x['shard'], x['attempt'], x['source'])),
                issues=sorted(issues, key=lambda x: (x['shard'] or '', x['source'] or '', x['code'], x['message'])))


def make_receipt(report, run, commit, slot, attempt):
    value = dict(version=1, run=run, commit=commit, shard=slot, attempt=attempt,
                 sha256=hashlib.sha256(read_bytes(report, MAX_REPORT)).hexdigest())
    identity(value)
    shard(value)
    return value
