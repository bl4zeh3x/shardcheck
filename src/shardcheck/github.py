"""Offline adapter for a trusted GitHub Actions needs context."""
import json

from .core import Invalid, MAX_JSON, require, unique_object, validate_manifest


def expected_manifest(bindings, env):
    mapping = {}
    for binding in bindings:
        job, sep, shard = binding.partition('=')
        require(sep and job and shard, 'expected a JOB=SHARD mapping')
        require(job not in mapping, f'duplicate job mapping {job!r}')
        mapping[job] = shard
    raw = env.get('SHARDCHECK_NEEDS', '')
    require(len(raw.encode('utf-8')) <= MAX_JSON, 'GitHub needs context exceeds size limit')
    try:
        needs = json.loads(raw, object_pairs_hook=unique_object)
    except (json.JSONDecodeError, RecursionError) as error:
        raise Invalid('SHARDCHECK_NEEDS must contain a GitHub needs JSON object') from error
    require(isinstance(needs, dict), 'GitHub needs context must be an object')
    run, commit = env.get('GITHUB_RUN_ID'), env.get('GITHUB_SHA')
    require(run, 'GITHUB_RUN_ID is required')
    require(commit, 'GITHUB_SHA is required')
    spec = dict(version=1, run=run, commit=commit, shards=[])
    for job, shard in mapping.items():
        record = needs.get(job)
        require(isinstance(record, dict), f'job {job!r} is absent from needs')
        result = record.get('result')
        require(result in ('success', 'failure'), f'job {job!r} has unusable result {result!r}')
        outputs = record.get('outputs')
        attempt = outputs.get('attempt') if isinstance(outputs, dict) else None
        require(isinstance(attempt, str) and 1 <= len(attempt) <= 10 and
                attempt.isascii() and attempt.isdecimal(),
                f'job {job!r} has no valid attempt output')
        spec['shards'].append(dict(shard=shard, attempt=int(attempt), allow_empty=False))
    validate_manifest(spec)
    return spec
