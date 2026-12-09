"""Offline adapter for a trusted GitHub Actions needs context."""
from .core import Invalid, MAX_JSON, integer, parse_json, require, validate_manifest


def attempt_number(raw):
    if isinstance(raw, str) and 1 <= len(raw) <= 10 and raw.isascii() and raw.isdecimal():
        value = int(raw)
        if integer(value):
            return value
    return None


def expected_manifest(bindings, env):
    mapping = {}
    for binding in bindings:
        job, sep, shard = binding.partition('=')
        require(sep and job and shard, 'expected a JOB=SHARD mapping')
        require(job not in mapping, f'duplicate job mapping {job!r}')
        mapping[job] = shard
    raw = env.get('SHARDCHECK_NEEDS', '')
    try:
        size = len(raw.encode('utf-8'))
    except UnicodeError as error:
        raise Invalid('SHARDCHECK_NEEDS must be UTF-8') from error
    require(size <= MAX_JSON, 'GitHub needs context exceeds size limit')
    needs = parse_json(raw, 'SHARDCHECK_NEEDS must contain a GitHub needs JSON object')
    require(isinstance(needs, dict), 'GitHub needs context must be an object')
    run, commit = env.get('GITHUB_RUN_ID'), env.get('GITHUB_SHA')
    require(run, 'GITHUB_RUN_ID is required')
    require(commit, 'GITHUB_SHA is required')
    current = attempt_number(env.get('GITHUB_RUN_ATTEMPT'))
    require('GITHUB_RUN_ATTEMPT' not in env or current is not None, 'invalid GITHUB_RUN_ATTEMPT')
    spec = dict(version=1, run=run, commit=commit, shards=[])
    for job, shard in mapping.items():
        record = needs.get(job)
        require(isinstance(record, dict), f'job {job!r} is absent from needs')
        result = record.get('result')
        require(result in ('success', 'failure'), f'job {job!r} has unusable result {result!r}')
        outputs = record.get('outputs')
        attempt = attempt_number(outputs.get('attempt')) if isinstance(outputs, dict) else None
        require(attempt is not None, f'job {job!r} has no valid attempt output')
        require(current is None or attempt <= current,
                f'job {job!r} reports attempt {attempt} after workflow attempt {current}')
        spec['shards'].append(dict(shard=shard, attempt=attempt, allow_empty=False))
    validate_manifest(spec)
    return spec
