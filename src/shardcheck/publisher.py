"""Stage the reports selected by a trusted ShardCheck result."""
import hashlib
from pathlib import Path
import shutil

from .core import (
    DIGEST, MAX_REPORT, MAX_SHARDS, MAX_TOTAL, Invalid, decode_json, no_links, read_bytes, require,
)

MAX_RESULT = 16 << 20


def prepare(result_path, artifacts, destination):
    result = decode_json(read_bytes(Path(result_path), MAX_RESULT), 'invalid check result JSON')
    require(isinstance(result, dict) and type(result.get('version')) is int and result['version'] == 1,
            'expected a version 1 check result')
    require(result.get('complete') is True and type(result.get('exit_code')) is int and
            result['exit_code'] in (0, 1),
            'incomplete evidence cannot be staged for a complete-suite publisher')
    verified = result.get('verified')
    require(isinstance(verified, list) and 1 <= len(verified) <= MAX_SHARDS and
            type(result.get('expected_shards')) is int and type(result.get('verified_shards')) is int and
            len(verified) == result.get('expected_shards') == result.get('verified_shards'),
            'check result has an invalid verified shard list')
    sources = set()
    remaining = MAX_TOTAL
    dest = no_links(Path(destination))
    dest.mkdir()
    try:
        for index, record in enumerate(verified):
            require(isinstance(record, dict), 'invalid verified shard record')
            source, digest = record.get('source'), record.get('sha256')
            require(isinstance(source, str) and source not in ('', '.', '..') and
                    Path(source).name == source and '\\' not in source and '\0' not in source,
                    'invalid source name')
            require(source not in sources, 'duplicate verified source')
            sources.add(source)
            require(isinstance(digest, str) and DIGEST.fullmatch(digest), 'invalid report digest')
            data = read_bytes(Path(artifacts) / source / 'report.xml', min(MAX_REPORT, remaining))
            remaining -= len(data)
            require(hashlib.sha256(data).hexdigest() == digest, 'report changed since validation')
            (dest / f'{index:04}.xml').write_bytes(data)
    except (Invalid, OSError, KeyboardInterrupt):
        shutil.rmtree(dest)
        raise
