import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from shardcheck import core
from shardcheck.cli import main
from fixtures import CASES, COMMIT, PASS, artifact, build, write_json


class ContractTests(unittest.TestCase):
    def test_fixture_catalog(self):
        for case, code in CASES.items():
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                manifest, reports = build(Path(tmp), case)
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    actual = main(['check', str(manifest), str(reports), '--json'])
                result = json.loads(output.getvalue())
                self.assertEqual(code, actual)
                self.assertEqual(result['exit_code'], code)
                self.assertEqual(result['complete'], code < 2)
                if code >= 2:
                    self.assertEqual(result['verdict'], 'unknown')

    def test_read_only_and_order_independent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest, reports = build(root, 'partial_rerun')
            before = {str(p): p.read_bytes() for p in root.rglob('*') if p.is_file()}
            original = core.entries
            first = core.check(manifest, reports)
            with patch.object(core, 'entries', side_effect=lambda p, n: list(reversed(original(p, n)))):
                second = core.check(manifest, reports)
            self.assertEqual(first, second)
            self.assertEqual(before, {str(p): p.read_bytes() for p in root.rglob('*') if p.is_file()})

    def test_incomplete_with_observed_failures_is_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest, reports = build(Path(tmp), 'missing_first')
            artifact(reports, 'failed', 'linux/1', data=b'<testsuite><testcase name="x"><error/></testcase></testsuite>')
            (reports / 'shard-3' / 'receipt.json').unlink()
            result = core.check(manifest, reports)
            self.assertEqual(result['exit_code'], 2)
            self.assertEqual(result['counts']['errors'], 1)
            self.assertEqual(result['verdict'], 'unknown')

    def test_diagnostics_identify_missing_attempt(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = core.check(*build(Path(tmp), 'missing_retry'))
            self.assertTrue(any(x['shard'] == 'linux/3' and 'attempt 2' in x['message'] for x in result['issues']))
            self.assertEqual([x['attempt'] for x in result['ignored']], [1])

    def test_receipt_is_exclusive_and_binds_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'report.xml'
            path.write_bytes(PASS)
            args = ['receipt', str(path), '--run', '1234', '--commit', COMMIT, '--shard', 'linux/1', '--attempt', '1']
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(args), 0)
                before = (path.parent / 'receipt.json').read_bytes()
                self.assertEqual(main(args), 3)
            self.assertEqual(before, (path.parent / 'receipt.json').read_bytes())
            self.assertEqual(core.receipt(path.parent / 'receipt.json')['sha256'], hashlib.sha256(PASS).hexdigest())

    def test_json_rejects_duplicate_keys_nonfinite_invalid_utf8(self):
        for value in [b'{"run":1,"run":2}', b'{"x":NaN}', b'\xff', b'{' * 2000]:
            with self.subTest(value=value[:30]), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / 'input.json'
                path.write_bytes(value)
                with self.assertRaises(core.Invalid):
                    core.load_json(path)

    def test_oversized_json_integer_preserves_distinct_exit_codes(self):
        oversized = b'{"version":' + b'9' * 5000 + b'}'
        for target, expected in [('manifest', 3), ('receipt', 2)]:
            with self.subTest(target=target), tempfile.TemporaryDirectory() as tmp:
                manifest, reports = build(Path(tmp), 'complete')
                path = manifest if target == 'manifest' else reports / 'shard-1' / 'receipt.json'
                path.write_bytes(oversized)
                result = subprocess.run(
                    [sys.executable, '-m', 'shardcheck', 'check', str(manifest), str(reports), '--json'],
                    capture_output=True, text=True)
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertEqual(json.loads(result.stdout)['verdict'], 'unknown')
                self.assertIn('JSON integer exceeds 20 digits', result.stdout)
                self.assertEqual(result.stderr, '')

    def test_strict_manifest_types(self):
        for field, value in [('version', True), ('version', 2), ('commit', 'abc'), ('run', '\x1b[0m'), ('shards', [])]:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                path, _ = build(Path(tmp), 'complete')
                config = json.loads(path.read_text())
                config[field] = value
                write_json(path, config)
                with self.assertRaises(core.Invalid):
                    core.manifest(path)
        for field, value in [('attempt', True), ('attempt', 0), ('attempt', 1.5), ('allow_empty', 'false')]:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                path, _ = build(Path(tmp), 'complete')
                config = json.loads(path.read_text())
                config['shards'][0][field] = value
                write_json(path, config)
                with self.assertRaises(core.Invalid):
                    core.manifest(path)

    def test_input_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest, reports = build(Path(tmp), 'complete')
            with patch.object(core, 'MAX_REPORT', 10):
                self.assertEqual(core.check(manifest, reports)['exit_code'], 2)
            with patch.object(core, 'MAX_TOTAL', len(PASS)):
                self.assertEqual(core.check(manifest, reports)['exit_code'], 2)
            with patch.object(core, 'MAX_JSON', 10):
                with self.assertRaises(core.Invalid):
                    core.check(manifest, reports)
            with patch.object(core, 'MAX_ARTIFACTS', 2):
                with self.assertRaises(core.Invalid):
                    core.check(manifest, reports)

    def test_fifo_and_symlinks_fail_without_opening(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'fifo'
            os.mkfifo(path)
            with self.assertRaises(core.Invalid):
                core.read_bytes(path, 10)
            link = Path(tmp) / 'link'
            link.symlink_to(path)
            with self.assertRaises(core.Invalid):
                core.read_bytes(link, 10)

    def test_unknown_file_and_directory_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest, reports = build(Path(tmp), 'complete')
            (reports / 'stray').write_text('no')
            self.assertEqual(core.check(manifest, reports)['exit_code'], 2)
            (reports / 'stray').unlink()
            (reports / 'alias').symlink_to(reports / 'shard-1', target_is_directory=True)
            self.assertEqual(core.check(manifest, reports)['exit_code'], 2)

    def test_invalid_cli_uses_exit_3(self):
        result = subprocess.run([sys.executable, '-m', 'shardcheck', 'check'], capture_output=True)
        self.assertEqual(result.returncode, 3)

    def test_full_sha256_commit_supported(self):
        value = core.make_receipt
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'report.xml'
            path.write_bytes(PASS)
            self.assertEqual(value(path, 'run', 'f' * 64, 'slot', 1)['commit'], 'f' * 64)


class XmlTests(unittest.TestCase):
    def test_error_precedence_multiple_failures(self):
        counts = core.junit(b'<testsuite><testcase name="a"><failure/><failure/><error/></testcase></testsuite>')
        self.assertEqual(counts['tests'], 1)
        self.assertEqual(counts['errors'], 1)
        self.assertEqual(counts['failures'], 0)

    def test_properties_logs_and_unicode(self):
        data = '<testsuites><testsuite><properties><property name="x" value="y"/></properties><testcase name="\u03bb"><system-out>log</system-out></testcase><system-err>log</system-err></testsuite></testsuites>'.encode()
        self.assertEqual(core.junit(data)['passed'], 1)

    def test_rejected_xml(self):
        cases = [b'<foo/>', b'<testsuite><testcase/></testsuite>',
                 b'<testsuite tests="-1"/>', b'<testsuite tests="1000000000000"/>',
                 b'<testsuite><testcase name="x"><skipped/><failure/></testcase></testsuite>',
                 b'<testsuite><testcase name="x"><failure/><skipped/></testcase></testsuite>',
                 b'<testsuite xmlns="urn:other"/>',
                 b'<!DOCTYPE testsuite SYSTEM "file:///etc/passwd"><testsuite/>',
                 '<?xml version="1.0" encoding="UTF-16"?><testsuite/>'.encode('utf-16'),
                 b'<?xml version="1.0" encoding="ISO-8859-1"?><testsuite/>',
                 b'<testsuite>' * 65 + b'</testsuite>' * 65]
        for case in cases:
            with self.subTest(case=case[:60]), self.assertRaises(core.Invalid):
                core.junit(case)

    def test_testcase_limit(self):
        with patch.object(core, 'MAX_TESTS', 2), self.assertRaises(core.Invalid):
            core.junit(PASS)


if __name__ == '__main__':
    unittest.main()
