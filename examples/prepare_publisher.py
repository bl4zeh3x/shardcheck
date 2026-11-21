"""Stage only verified reports for an existing publisher, excluding obsolete attempts.

Local check JSON must be trusted. The input tree must remain quiescent. Files are
read and digest-checked again before copying. A failed preparation is never published.
"""
import hashlib
import json
from pathlib import Path
import sys
from shardcheck.core import Invalid, MAX_REPORT, read_bytes


def prepare(result_path, artifacts, destination):
    result = json.loads(Path(result_path).read_text())
    if result.get('complete') is not True or result.get('exit_code') not in (0, 1):
        raise Invalid('incomplete evidence cannot be staged for a complete-suite publisher')
    dest = Path(destination)
    dest.mkdir()  # Exclusive, no accidental overwrites or inclusion of old files.
    for index, record in enumerate(result['verified']):
        source = record['source']
        if source in ('.', '..') or Path(source).name != source or '\\' in source:
            raise Invalid('invalid source name')
        data = read_bytes(Path(artifacts) / source / 'report.xml', MAX_REPORT)
        if hashlib.sha256(data).hexdigest() != record['sha256']:
            raise Invalid('report changed since validation')
        (dest / f'{index:04}.xml').write_bytes(data)


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit('usage: prepare_publisher.py RESULT ARTIFACTS DESTINATION')
    try:
        prepare(*sys.argv[1:])
    except (Invalid, OSError, KeyError, TypeError, AttributeError, json.JSONDecodeError) as error:
        print(f'Cannot stage reports: {ascii(str(error))}', file=sys.stderr)
        sys.exit(3)
    print(f'Selected reports staged in {ascii(sys.argv[3])}')
