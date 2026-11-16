"""Run three complete end-to-end scenarios using the installed CLI.

Controlled fixture, not production evidence. No network or persistent writes.
"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        artifacts = root / 'artifacts'
        artifacts.mkdir()
        manifest = dict(version=1, run='demo-123', commit='a' * 40,
                        shards=[dict(shard=f'linux/{i}', attempt=1, allow_empty=False) for i in range(1, 4)])
        path = root / 'manifest.json'

        def make(index, attempt):
            directory = artifacts / f'shard-{index}-attempt-{attempt}'
            directory.mkdir()
            report = directory / 'report.xml'
            report.write_text('<testsuite tests="10">' + ''.join(f'<testcase name="case-{i}"/>' for i in range(10)) + '</testsuite>')
            subprocess.run([sys.executable, '-m', 'shardcheck', 'receipt', str(report),
                            '--run', manifest['run'], '--commit', manifest['commit'],
                            '--shard', f'linux/{index}', '--attempt', str(attempt)], check=True,
                           stdout=subprocess.DEVNULL)

        def show(label, expected):
            path.write_text(json.dumps(manifest))
            result = subprocess.run([sys.executable, '-m', 'shardcheck', 'check', str(path), str(artifacts)], capture_output=True, text=True)
            print('\n' + label + '\n' + result.stdout + f'Exit {result.returncode}', flush=True)
            if result.returncode != expected:
                raise RuntimeError(result.stderr or 'unexpected result')

        for i in range(1, 4):
            make(i, 1)
        show('Complete initial run', 0)
        shutil.rmtree(artifacts / 'shard-2-attempt-1')
        shutil.rmtree(artifacts / 'shard-3-attempt-1')
        show('Only 10 passing tests from one of three shards', 2)
        make(2, 1)
        make(3, 1)
        manifest['shards'][2]['attempt'] = 2
        show('Missing required rerun, despite old passing report', 2)
        make(3, 2)
        show('Partial rerun with explicit carry-forward', 0)


if __name__ == '__main__':
    main()
