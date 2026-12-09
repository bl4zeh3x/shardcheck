"""Compare the installed CLI and independent shell recipe before publisher staging."""
import json
from pathlib import Path
import os
import subprocess
import sys
import time

from shardcheck.publisher import prepare

ROOT = Path(__file__).resolve().parents[1]
SHARDS = [f'shard{i}=linux/{i}' for i in range(1, 4)]


def command(args, env):
    start = time.perf_counter()
    process = subprocess.run(args, env=env, capture_output=True, text=True, timeout=90)
    return dict(code=process.returncode, stdout=process.stdout, stderr=process.stderr,
                seconds=time.perf_counter() - start)


def compare(artifacts, output, env):
    output.mkdir(exist_ok=True)
    python = [sys.executable, '-m', 'shardcheck']
    manifest = output / 'expected.json'
    shell_manifest = output / 'expected-shell.json'
    stages = {
        'shardcheck_manifest': command(
            [*python, 'github-manifest', str(manifest),
             *(arg for mapping in SHARDS for arg in ('--shard', mapping))], env),
        'shell_manifest': command(
            ['bash', str(ROOT / 'benchmarks/github_shell_manifest.sh'), str(shell_manifest), *SHARDS], env),
    }
    codes = {}
    for name, path, args in (
        ('shardcheck', manifest, [*python, 'check', str(manifest), str(artifacts), '--json']),
        ('shell', shell_manifest, ['bash', str(ROOT / 'benchmarks/shell_check.sh'),
                                   str(shell_manifest), str(artifacts)]),
    ):
        if stages[f'{name}_manifest']['code']:
            codes[name] = 3
            continue
        stages[name] = command(args, env)
        codes[name] = stages[name]['code']
    if 'shardcheck' in stages:
        result = output / 'result.json'
        result.write_text(stages['shardcheck']['stdout'], encoding='utf-8')
        if codes['shardcheck'] in (0, 1):
            prepare(result, artifacts, output / 'publishable')
    summary = dict(run=env['GITHUB_RUN_ID'], commit=env['GITHUB_SHA'],
                   attempt=int(env['GITHUB_RUN_ATTEMPT']), scenario=env['SCENARIO'],
                   needs=json.loads(env['SHARDCHECK_NEEDS']), codes=codes, stages=stages)
    (output / 'comparison.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    code = codes['shardcheck'] if codes['shardcheck'] == codes['shell'] else 3
    (output / 'exit-code').write_text(f'{code}\n', encoding='utf-8')
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == '__main__':
    output = Path(sys.argv[2])
    summary = compare(Path(sys.argv[1]), output, os.environ.copy())
    scenario, attempt = summary['scenario'], summary['attempt']
    expected = {
        'pass': {0}, 'failing': {1}, 'missing': {2}, 'wrong-run': {2},
        'wrong-commit': {2}, 'producer-failed': {2, 3}, 'cancel': {2, 3},
        'repair': {1} if attempt == 1 else {0},
        'stale': {1} if attempt == 1 else {2},
        'stale-passing': {0} if attempt == 1 else {2},
    }[scenario]
    expected_attempts = [attempt] * 3
    if scenario in ('repair', 'stale', 'stale-passing') and attempt > 1:
        expected_attempts = [1, 1, attempt]
    manifest = output / 'expected.json'
    observed_attempts = ([row['attempt'] for row in json.loads(manifest.read_text())['shards']]
                         if manifest.exists() else None)
    codes_ok = len(set(summary['codes'].values())) == 1 and set(summary['codes'].values()) <= expected
    attempts_ok = observed_attempts == expected_attempts or (
        observed_attempts is None and 3 in expected)
    observation = dict(expected_exits=sorted(expected), expected_attempts=expected_attempts,
                       observed_attempts=observed_attempts, matches=codes_ok and attempts_ok)
    (output / 'expectation.json').write_text(json.dumps(observation, indent=2) + '\n', encoding='utf-8')
    if not observation['matches']:
        print('Observed outcome or attempt membership differs from expectation', file=sys.stderr)
        (output / 'exit-code').write_text('3\n', encoding='utf-8')
