"""Linux child-process resource benchmark. Includes CLI startup, excludes fixture creation."""
import hashlib
import json
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from fixtures import artifact, COMMIT, write_json


def run(destination):
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        reports = root / 'artifacts'
        reports.mkdir()
        spec = dict(version=1, run='1234', commit=COMMIT, shards=[])
        for i in range(64):
            count = 1563 if i < 32 else 1562
            data = b'<testsuite>' + b''.join(f'<testcase name="case-{j}"/>'.encode() for j in range(count)) + b'</testsuite>'
            artifact(reports, f'shard-{i:02}', f'linux/{i}', data=data)
            spec['shards'].append(dict(shard=f'linux/{i}', attempt=1, allow_empty=False))
        manifest = root / 'manifest.json'
        write_json(manifest, spec)
        before = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
        commands = {
            'shardcheck': [sys.executable, '-m', 'shardcheck', 'check', str(manifest), str(reports), '--json'],
            'junitparser_merge': [sys.executable, str(ROOT / 'benchmarks/junitparser_merge.py'), str(manifest), str(reports)],
            'merge_model': [sys.executable, str(ROOT / 'benchmarks/merge.py'), str(manifest), str(reports)],
            'shell_preflight': ['bash', str(ROOT / 'benchmarks/shell_check.sh'), str(manifest), str(reports)],
        }
        # Interleave tools to reduce systematic order bias. Three warm-cache observations each.
        for repeat in range(3):
            for name, cmd in commands.items():
                rss_path = root / 'rss.txt'
                start = time.perf_counter()
                proc = subprocess.run([sys.executable, str(ROOT / 'benchmarks/measure.py'), str(rss_path), *cmd],
                                      capture_output=True, text=True, timeout=120)
                measurement = json.loads(rss_path.read_text())
                seconds = measurement['seconds']
                rows.append(dict(tool=name, repeat=repeat + 1, seconds=seconds,
                                 peak_rss_kib=measurement['peak_rss_kib'],
                                 exit_code=proc.returncode, stderr=proc.stderr))
        unchanged = all(hashlib.sha256((root / path).read_bytes()).hexdigest() == digest for path, digest in before.items())
    summary = {}
    for name in commands:
        selected = [r for r in rows if r['tool'] == name]
        summary[name] = dict(median_seconds=statistics.median(r['seconds'] for r in selected),
                             max_peak_rss_mib=max(r['peak_rss_kib'] for r in selected) / 1024,
                             all_exit_zero=all(r['exit_code'] == 0 for r in selected))
    result = dict(platform=platform.platform(), python=sys.version, shards=64, testcases=100000,
                  cpu=Path('/proc/cpuinfo').read_text().split('model name')[1].splitlines()[0].lstrip('\t: '),
                  methodology='Three interleaved warm-cache CLI invocations per tool. Linux getrusage(RUSAGE_CHILDREN) high-water RSS from a fresh measurement subprocess, not sum of simultaneous child RSS. Fixture generation excluded. Shared container, no isolated CPU allocation.',
                  inputs_unchanged=unchanged, summary=summary, observations=rows)
    Path(destination).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(summary, indent=2))
    return 0 if unchanged and all(row['exit_code'] == 0 for row in rows) else 1


if __name__ == '__main__':
    sys.exit(run(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'evidence/performance.json'))
