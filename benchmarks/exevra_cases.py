"""Compare Exevra's aggregate policy with ShardCheck's receipt policy."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from fixtures import COMMIT, artifact, write_json

CASES = {
    'complete': (0, 0),
    'missing': (2, 1),
    'partial_rerun': (0, 0),
    'old_report_in_expected_slot': (2, 0),
    'missing_retry_with_attempt_aware_collection': (2, 1),
    'wrong_run': (2, 0),
    'changed_bytes': (2, 0),
    'skipped_shard': (0, 1),
    'changed_test_identity': (0, 1),
}

CONFIG = """version: 1
baseline: baseline.json
command: cp seed.xml baseline-report.xml
reports:
  - baseline-report.xml
aggregation:
  root: exevra-artifacts
  shards: [shard-1, shard-2, shard-3]
  reports: [report.xml]
policy:
  default:
    min_executed: 1
    max_drop_percent: 0
    identity: enforce
"""


def run(exevra, output):
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        suites = {i: (
            f'<testsuite name="shard-{i}"><testcase name="test-{i}" classname="Fixture{i}"/>'
            '</testsuite>'
        ).encode() for i in (1, 2, 3)}
        (root / '.exevra.yml').write_text(CONFIG, encoding='utf-8')
        (root / 'seed.xml').write_bytes(b'<testsuites>' + b''.join(suites.values()) + b'</testsuites>')
        subprocess.run([exevra, 'record', '--write'], cwd=root, timeout=30, check=True)
        for case, expected in CASES.items():
            directory = root / case
            artifacts = directory / 'artifacts'
            layout = directory / 'exevra-artifacts'
            artifacts.mkdir(parents=True)
            layout.mkdir()
            for name in ('.exevra.yml', 'baseline.json'):
                shutil.copyfile(root / name, directory / name)
            retry = case in ('partial_rerun', 'old_report_in_expected_slot',
                             'missing_retry_with_attempt_aware_collection')
            write_json(directory / 'manifest.json', dict(version=1, run='1234', commit=COMMIT,
                shards=[dict(shard=f'shard-{i}', attempt=2 if retry and i == 3 else 1, allow_empty=False)
                        for i in suites]))
            for i, data in suites.items():
                if i == 3 and case == 'missing':
                    continue
                name = f'shard-{i}'
                if i == 3 and case == 'skipped_shard':
                    data = data.replace(b'/></testsuite>', b'><skipped/></testcase></testsuite>')
                if i == 3 and case == 'changed_test_identity':
                    data = data.replace(b'test-3', b'renamed-3')
                initial = artifact(artifacts, name, name, data=data,
                                   run='unrelated' if i == 3 and case == 'wrong_run' else '1234')
                report = initial / 'report.xml'
                if i == 3 and case == 'changed_bytes':
                    report.write_bytes(data + b'<!-- different bytes -->')
                if i == 3 and case == 'partial_rerun':
                    report = artifact(artifacts, name + '-retry', name, attempt=2, data=data) / 'report.xml'
                if i == 3 and case == 'missing_retry_with_attempt_aware_collection':
                    continue
                (layout / name).mkdir()
                shutil.copyfile(report, layout / name / 'report.xml')
            shardcheck = subprocess.run(
                [sys.executable, '-m', 'shardcheck', 'check', 'manifest.json', 'artifacts', '--json'],
                cwd=directory, capture_output=True, text=True, timeout=30)
            aggregate = subprocess.run([exevra, 'aggregate', '--format', 'json'], cwd=directory,
                                       capture_output=True, text=True, timeout=30)
            rows.append(dict(case=case, expected=list(expected),
                             observed=[shardcheck.returncode, aggregate.returncode],
                             shardcheck=dict(stdout=shardcheck.stdout, stderr=shardcheck.stderr),
                             exevra=dict(stdout=aggregate.stdout, stderr=aggregate.stderr)))
    output.write_text(json.dumps(rows, indent=2) + '\n', encoding='utf-8')
    for row in rows:
        print(row['case'], *row['observed'])
    return int(any(row['expected'] != row['observed'] for row in rows))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exevra', type=lambda value: str(Path(value).resolve(strict=True)))
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    sys.exit(run(args.exevra, args.output))
