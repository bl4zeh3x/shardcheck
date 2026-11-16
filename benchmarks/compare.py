"""Run the same fixture bytes through all three tools; retain stdout and stderr."""
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from fixtures import CASES, build


def run(destination):
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for case, expected in CASES.items():
            manifest, reports = build(Path(tmp) / case, case)
            commands = {
                'shardcheck': [sys.executable, '-m', 'shardcheck', 'check', str(manifest), str(reports), '--json'],
                'junitparser_merge': [sys.executable, str(ROOT / 'benchmarks/junitparser_merge.py'), str(manifest), str(reports)],
                'merge_model': [sys.executable, str(ROOT / 'benchmarks/merge.py'), str(manifest), str(reports)],
                'shell_preflight': ['bash', str(ROOT / 'benchmarks/shell_check.sh'), str(manifest), str(reports)],
            }
            for name, cmd in commands.items():
                start = time.perf_counter()
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                rows.append(dict(case=case, tool=name, expected_exit=expected, actual_exit=proc.returncode,
                                 matches_contract=expected == proc.returncode,
                                 seconds=time.perf_counter() - start,
                                 stdout=proc.stdout.replace(tmp, '<fixtures>'),
                                 stderr=proc.stderr.replace(tmp, '<fixtures>')))
    payload = dict(platform=platform.platform(), python=sys.version, fixture_origin='self-authored controlled cases',
                   timing_note='Single invocation per small case, includes process startup; not a performance distribution.',
                   rows=rows)
    Path(destination).write_text(json.dumps(payload, indent=2) + '\n')
    for name in ('shardcheck', 'junitparser_merge', 'merge_model', 'shell_preflight'):
        selected = [r for r in rows if r['tool'] == name]
        print(name, sum(r['matches_contract'] for r in selected), '/', len(selected))
    return 0 if all(r['matches_contract'] for r in rows if r['tool'] == 'shardcheck') else 1


if __name__ == '__main__':
    sys.exit(run(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'evidence/comparison.json'))
