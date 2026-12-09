"""Public CLI. JSON is a stable, versioned interface; terminal strings are escaped."""
import argparse
import json
import os
from pathlib import Path
import sys

from . import __version__
from .core import Invalid, check, make_receipt, no_links
from .github import expected_manifest
from .publisher import prepare


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(3, f'{self.prog}: {message}\n')


def main(argv=None):
    parser = Parser(prog='shardcheck', description='Validate expected CI evidence before publishing JUnit results.')
    parser.add_argument('--version', action='version', version=__version__)
    sub = parser.add_subparsers(dest='command', required=True, parser_class=Parser)
    validate = sub.add_parser('check', help='Read-only validation of the declared shard set')
    validate.add_argument('manifest', type=Path)
    validate.add_argument('artifacts', type=Path)
    validate.add_argument('--json', action='store_true', help='Print deterministic version 1 JSON')
    seal = sub.add_parser('receipt', help='Create receipt.json beside report.xml without overwriting')
    seal.add_argument('report', type=Path)
    seal.add_argument('--run', required=True)
    seal.add_argument('--commit', required=True)
    seal.add_argument('--shard', required=True)
    seal.add_argument('--attempt', required=True, type=int)
    github = sub.add_parser('github-manifest', help='Build a manifest from GitHub Actions job outputs')
    github.add_argument('manifest', type=Path)
    github.add_argument('--shard', action='append', required=True, metavar='JOB=SHARD')
    stage = sub.add_parser('stage', help='Copy only verified JUnit reports to a new directory')
    stage.add_argument('result', type=Path, help='Trusted JSON output from check --json')
    stage.add_argument('artifacts', type=Path)
    stage.add_argument('destination', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == 'github-manifest':
            spec = expected_manifest(args.shard, os.environ)
            with no_links(args.manifest).open('x', encoding='utf-8') as output:
                output.write(json.dumps(spec, sort_keys=True, indent=2) + '\n')
            return 0
        if args.command == 'receipt':
            if args.report.name != 'report.xml':
                raise Invalid('report must be named report.xml')
            rec = make_receipt(args.report, args.run, args.commit, args.shard, args.attempt)
            dest = no_links(args.report.parent / 'receipt.json')
            with dest.open('x', encoding='utf-8') as output:
                output.write(json.dumps(rec, sort_keys=True, indent=2) + '\n')
            print('Receipt created. Metadata is caller-supplied, not authenticated.')
            return 0
        if args.command == 'stage':
            prepare(args.result, args.artifacts, args.destination)
            print('Selected reports staged in ' + ascii(str(args.destination)))
            return 0
        result = check(args.manifest, args.artifacts)
    except (Invalid, OSError) as error:
        result = dict(version=1, complete=False, verdict='unknown', exit_code=3,
                      error=str(error))
    if getattr(args, 'json', False):
        print(json.dumps(result, sort_keys=True, indent=2, ensure_ascii=True))
    elif result['exit_code'] == 3:
        print('SETUP ERROR ' + ascii(result['error']), file=sys.stderr)
    else:
        print(f'{"COMPLETE" if result["complete"] else "INCOMPLETE"} '
              f'{result["verified_shards"]}/{result["expected_shards"]} shards; '
              f'suite verdict {result["verdict"]}')
        counts = result['counts']
        print(f'Observed in verified shards: {counts["passed"]} passed, '
              f'{counts["failures"]} failed, {counts["errors"]} errors, {counts["skipped"]} skipped')
        for issue in result['issues']:
            print(f'{issue["code"]} {ascii(issue["shard"] or issue["source"])}: {ascii(issue["message"])}')
        for item in result['ignored']:
            print(f'Ignored earlier attempt {item["attempt"]} for {ascii(item["shard"])}')
    return result['exit_code']


if __name__ == '__main__':
    sys.exit(main())
