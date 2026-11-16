"""Controlled reproductions, not captured production data or independent validation."""
import hashlib
import json
from pathlib import Path
import shutil

COMMIT = 'a' * 40
PASS = b'<testsuite tests="10" failures="0" errors="0" skipped="0">' + b''.join(
    f'<testcase name="test_{i}"/>'.encode() for i in range(10)) + b'</testsuite>'
FAIL = b'<testsuite tests="1" failures="1"><testcase name="fails"><failure>assertion</failure></testcase></testsuite>'
EMPTY = b'<testsuite tests="0"/>'
CASES = {
    'complete': 0, 'reported_failure': 1, 'one_of_three': 2,
    'missing_first': 2, 'missing_last': 2, 'no_artifacts': 2,
    'partial_rerun': 0, 'missing_retry': 2, 'old_failure_replaced': 0,
    'carry_forward_failure': 1, 'duplicate': 2, 'conflicting_duplicate': 2,
    'wrong_commit': 2, 'wrong_run': 2, 'unexpected_shard': 2,
    'future_attempt': 2, 'bad_hash': 2, 'malformed_xml': 2,
    'truncated_xml': 2, 'false_counters': 2, 'empty': 2,
    'allowed_empty': 0, 'skipped': 0, 'nested_suites': 0,
    'entity': 2, 'unsafe_path': 2, 'missing_receipt': 2,
    'duplicate_manifest': 3, 'unknown_manifest_field': 3,
}


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def artifact(root, name, slot, attempt=1, data=PASS, **overrides):
    directory = root / name
    directory.mkdir()
    (directory / 'report.xml').write_bytes(data)
    rec = dict(version=1, run='1234', commit=COMMIT, shard=slot,
               attempt=attempt, sha256=hashlib.sha256(data).hexdigest())
    rec.update(overrides)
    write_json(directory / 'receipt.json', rec)
    return directory


def build(root: Path, case: str):
    root.mkdir(parents=True, exist_ok=True)
    reports = root / 'artifacts'
    reports.mkdir()
    spec = dict(version=1, run='1234', commit=COMMIT,
                shards=[dict(shard=f'linux/{i}', attempt=1, allow_empty=False) for i in range(1, 4)])
    for i in range(1, 4):
        artifact(reports, f'shard-{i}', f'linux/{i}')
    one = reports / 'shard-1'
    if case in {'missing_first', 'missing_last', 'one_of_three', 'no_artifacts'}:
        missing = {'missing_first': [1], 'missing_last': [3], 'one_of_three': [2, 3], 'no_artifacts': [1, 2, 3]}[case]
        for i in missing:
            shutil.rmtree(reports / f'shard-{i}')
    if case in {'partial_rerun', 'missing_retry', 'old_failure_replaced', 'carry_forward_failure'}:
        spec['shards'][2]['attempt'] = 2
        if case != 'missing_retry':
            artifact(reports, 'shard-3-retry', 'linux/3', attempt=2)
        if case == 'old_failure_replaced':
            shutil.rmtree(reports / 'shard-3')
            artifact(reports, 'shard-3', 'linux/3', data=FAIL)
        if case == 'carry_forward_failure':
            shutil.rmtree(one)
            artifact(reports, 'shard-1', 'linux/1', data=FAIL)
    if case in {'duplicate', 'conflicting_duplicate'}:
        artifact(reports, 'duplicate', 'linux/1', data=PASS if case == 'duplicate' else FAIL)
    if case in {'wrong_commit', 'wrong_run', 'unexpected_shard', 'future_attempt', 'bad_hash'}:
        update = {'wrong_commit': {'commit': 'b' * 40}, 'wrong_run': {'run': 'other'},
                  'unexpected_shard': {'shard': 'mac/1'}, 'future_attempt': {'attempt': 2},
                  'bad_hash': {'sha256': '0' * 64}}[case]
        rec = json.loads((one / 'receipt.json').read_text())
        rec.update(update)
        write_json(one / 'receipt.json', rec)
    xml = {
        'reported_failure': FAIL, 'malformed_xml': b'not xml', 'truncated_xml': PASS[:-5],
        'false_counters': b'<testsuite tests="2"><testcase name="x"/></testsuite>',
        'empty': EMPTY, 'allowed_empty': EMPTY,
        'skipped': b'<testsuite tests="1" skipped="1"><testcase name="x"><skipped/></testcase></testsuite>',
        'nested_suites': b'<testsuites tests="1"><testsuite tests="1"><testsuite tests="1"><testcase name="x"/></testsuite></testsuite></testsuites>',
        'entity': b'<!DOCTYPE testsuite [<!ENTITY x "secret">]><testsuite><testcase name="&x;"/></testsuite>',
    }
    if case in xml:
        shutil.rmtree(one)
        artifact(reports, 'shard-1', 'linux/1', data=xml[case])
    if case == 'allowed_empty':
        spec['shards'][0]['allow_empty'] = True
    if case == 'unsafe_path':
        (one / 'report.xml').unlink()
        (one / 'report.xml').symlink_to(reports / 'shard-2' / 'report.xml')
    if case == 'missing_receipt':
        (one / 'receipt.json').unlink()
    if case == 'duplicate_manifest':
        spec['shards'].append(spec['shards'][0])
    if case == 'unknown_manifest_field':
        spec['allow_empy'] = True
    write_json(root / 'manifest.json', spec)
    return root / 'manifest.json', reports
