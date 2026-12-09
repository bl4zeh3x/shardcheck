"""Stage the reports selected by a trusted ShardCheck result."""
import hashlib
from pathlib import Path
import shutil

from .core import DIGEST, MAX_REPORT, MAX_SHARDS, Invalid, no_links, parse_json, read_bytes, require


def prepare(result_path, artifacts, destination):
    try:
        text = Path(result_path).read_text(encoding='utf-8')
    except UnicodeError as error:
        raise Invalid('invalid check result JSON') from error
    result = parse_json(text, 'invalid check result JSON')
    require(isinstance(result, dict) and result.get('version') == 1,
            'expected a version 1 check result')
    require(result.get('complete') is True and result.get('exit_code') in (0, 1),
            'incomplete evidence cannot be staged for a complete-suite publisher')
    verified = result.get('verified')
    require(isinstance(verified, list) and 1 <= len(verified) <= MAX_SHARDS and
            len(verified) == result.get('expected_shards') == result.get('verified_shards'),
            'check result has an invalid verified shard list')
    dest = no_links(Path(destination))
    dest.mkdir()
    try:
        for index, record in enumerate(verified):
            require(isinstance(record, dict), 'invalid verified shard record')
            source, digest = record.get('source'), record.get('sha256')
            require(isinstance(source, str) and source not in ('', '.', '..') and
                    Path(source).name == source and '\\' not in source and '\0' not in source,
                    'invalid source name')
            require(isinstance(digest, str) and DIGEST.fullmatch(digest), 'invalid report digest')
            data = read_bytes(Path(artifacts) / source / 'report.xml', MAX_REPORT)
            require(hashlib.sha256(data).hexdigest() == digest, 'report changed since validation')
            (dest / f'{index:04}.xml').write_bytes(data)
    except (Invalid, OSError):
        shutil.rmtree(dest)
        raise
