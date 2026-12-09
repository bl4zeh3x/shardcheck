"""Run both integration paths on actual Node JUnit and simulated GitHub needs."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'examples'))
from validation import compare
from shardcheck.core import make_receipt

COMMIT = 'a' * 40
CASES = (
    ('success', [1, 1, 1], [(1, 1), (2, 1), (3, 1)], 0),
    ('failing', [1, 1, 1], [(1, 1), (2, 1), (3, 1)], 1),
    ('missing', [1, 1, 1], [(1, 1), (2, 1)], 2),
    ('repair', [1, 1, 2], [(1, 1), (2, 1), (3, 1), (3, 2)], 0),
    ('stale', [1, 1, 2], [(1, 1), (2, 1), (3, 1)], 2),
    ('stale-passing', [1, 1, 2], [(1, 1), (2, 1), (3, 1)], 2),
    ('full-rerun', [2, 2, 2], [(1, 1), (2, 1), (3, 1), (1, 2), (2, 2), (3, 2)], 0),
    ('collector-only', [1, 1, 1], [(1, 1), (2, 1), (3, 1)], 0),
    ('wrong-run', [1, 1, 1], [(1, 1), (2, 1), (3, 1)], 2),
    ('wrong-commit', [1, 1, 1], [(1, 1), (2, 1), (3, 1)], 2),
    ('producer-failed', [1, 1, 1], [(1, 1), (2, 1)], 2),
    ('producer-cancelled', [1, 1, 1], [(1, 1), (2, 1)], 3),
    ('missing-output', [1, 1, 1], [(1, 1), (2, 1), (3, 1)], 3),
    ('future-output', [1, 1, 3], [(1, 1), (2, 1), (3, 1)], 3),
)


def main(destination):
    rows = []
    with tempfile.TemporaryDirectory() as directory:
        for name, attempts, reports, wanted in CASES:
            root = Path(directory) / name
            artifacts = root / 'artifacts'
            artifacts.mkdir(parents=True)
            needs = {f'shard{i}': dict(result='success', outputs=dict(attempt=str(attempt)))
                     for i, attempt in enumerate(attempts, 1)}
            if name in ('failing', 'producer-failed', 'stale'):
                needs['shard3']['result'] = 'failure'
            if name == 'producer-cancelled':
                needs['shard3']['result'] = 'cancelled'
            if name == 'missing-output':
                needs['shard3']['outputs'] = {}
            run_attempt = 2 if name in ('collector-only', 'future-output') else max(attempts)
            env = dict(os.environ, GITHUB_RUN_ID='345', GITHUB_SHA=COMMIT,
                       GITHUB_RUN_ATTEMPT=str(run_attempt), SCENARIO=name,
                       SHARDCHECK_NEEDS=json.dumps(needs))
            for slot, attempt in reports:
                artifact = artifacts / f'shardcheck-345-{slot}-{attempt}'
                artifact.mkdir()
                path = artifact / 'report.xml'
                with path.open('wb') as report:
                    run = subprocess.run(
                        ['node', '--test', '--test-reporter=junit', str(ROOT / 'examples/ci-shard.test.mjs')],
                        env=dict(env, SHARD=str(slot), GITHUB_RUN_ATTEMPT=str(attempt)),
                        stdout=report, check=False, timeout=30)
                expected_failure = slot == 3 and attempt == 1 and name in ('failing', 'repair', 'stale')
                if run.returncode != int(expected_failure):
                    raise RuntimeError(f'Unexpected Node exit {run.returncode} in {name}, shard {slot}@{attempt}')
                report_run = 'wrong' if name == 'wrong-run' and slot == 3 else '345'
                commit = 'b' * 40 if name == 'wrong-commit' and slot == 3 else COMMIT
                receipt = make_receipt(path, report_run, commit, f'linux/{slot}', attempt)
                (artifact / 'receipt.json').write_text(json.dumps(receipt), encoding='utf-8')
            output = root / 'comparison'
            row = compare(artifacts, output, env)
            row['expected_code'] = wanted
            row['artifact_names'] = sorted(path.name for path in artifacts.iterdir())
            row['published'] = sorted(path.name for path in (output / 'publishable').glob('*.xml'))
            rows.append(row)
            if wanted == 0:
                result = json.loads((output / 'result.json').read_text())
                assert {item['shard']: item['attempt'] for item in result['verified']} == dict(
                    zip((f'linux/{i}' for i in range(1, 4)), attempts))
            assert len(row['published']) == (3 if wanted in (0, 1) else 0)
    result = dict(origin='Local Node JUnit generation with simulated GitHub needs, artifact availability and rerun metadata',
                  node=subprocess.check_output(['node', '--version'], text=True).strip(), rows=rows)
    Path(destination).write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    return int(any(set(row['codes'].values()) != {row['expected_code']} for row in rows))


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
