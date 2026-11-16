"""Create expected identities from job outputs, never from downloaded artifacts.

Reusable jobs expose their attempt before running tests. GitHub retains outputs
for jobs not included in a partial rerun. Missing outputs fail closed.
"""
import json
import os
from pathlib import Path
import sys
from shardcheck.core import Invalid, manifest


def main():
    spec = dict(version=1, run=os.environ['GITHUB_RUN_ID'], commit=os.environ['GITHUB_SHA'], shards=[])
    for index in range(1, 4):
        value = os.environ.get(f'SHARD{index}_ATTEMPT', '')
        if not value.isascii() or not value.isdecimal() or int(value) < 1:
            raise Invalid(f'shard {index} has no trustworthy attempt output; do not infer it from artifacts')
        spec['shards'].append(dict(shard=f'linux/{index}', attempt=int(value), allow_empty=False))
    path = Path(sys.argv[1])
    with path.open('x') as stream:
        json.dump(spec, stream, indent=2)
        stream.write('\n')
    manifest(path)


if __name__ == '__main__':
    main()
