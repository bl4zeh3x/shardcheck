from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from shardcheck import publisher
from shardcheck.core import Invalid, check
from fixtures import COMMIT, build

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'examples'))
from prepare_publisher import prepare


class IntegrationTests(unittest.TestCase):
    def test_expected_manifest_uses_job_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'expected.json'
            env = dict(os.environ, GITHUB_RUN_ID='1234', GITHUB_SHA=COMMIT,
                       SHARD1_ATTEMPT='1', SHARD2_ATTEMPT='1', SHARD3_ATTEMPT='2')
            result = subprocess.run([sys.executable, str(ROOT / 'examples/github_manifest.py'), str(path)],
                                    env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual([s['attempt'] for s in json.loads(path.read_text())['shards']], [1, 1, 2])

    def test_missing_job_output_does_not_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, GITHUB_RUN_ID='1234', GITHUB_SHA=COMMIT,
                       SHARD1_ATTEMPT='1', SHARD2_ATTEMPT='1', SHARD3_ATTEMPT='')
            result = subprocess.run([sys.executable, str(ROOT / 'examples/github_manifest.py'), str(Path(tmp) / 'expected.json')],
                                    env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)

    def test_publisher_excludes_replaced_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest, artifacts = build(root, 'old_failure_replaced')
            result = root / 'result.json'
            result.write_text(json.dumps(check(manifest, artifacts)))
            destination = root / 'publishable'
            prepare(result, artifacts, destination)
            reports = list(destination.glob('*.xml'))
            self.assertEqual(len(reports), 3)
            self.assertTrue(all(b'<failure' not in path.read_bytes() for path in reports))

    def test_publisher_rejects_incomplete_and_changed_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest, artifacts = build(root, 'missing_retry')
            result = root / 'result.json'
            result.write_text(json.dumps(check(manifest, artifacts)))
            with self.assertRaises(Invalid):
                prepare(result, artifacts, root / 'publishable')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest, artifacts = build(root, 'complete')
            result = root / 'result.json'
            result.write_text(json.dumps(check(manifest, artifacts)))
            (artifacts / 'shard-3/report.xml').write_text('<testsuite/>')
            destination = root / 'publishable'
            with self.assertRaisesRegex(Invalid, 'report changed'):
                prepare(result, artifacts, destination)
            self.assertFalse(destination.exists())
    def test_stage_rejects_oversize_wrong_types_and_duplicate_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest, artifacts = build(root, 'complete')
            payload = check(manifest, artifacts)
            result, destination = root / 'result.json', root / 'publishable'
            result.write_text(json.dumps(payload))
            with patch.object(publisher, 'MAX_RESULT', 100):
                with self.assertRaisesRegex(Invalid, 'byte limit'):
                    prepare(result, artifacts, destination)
            with patch.object(publisher, 'MAX_TOTAL', 1):
                with self.assertRaisesRegex(Invalid, 'byte limit'):
                    prepare(result, artifacts, destination)
            for field, value in [('version', True), ('exit_code', False), ('expected_shards', 3.0)]:
                with self.subTest(field=field):
                    result.write_text(json.dumps(dict(payload, **{field: value})))
                    with self.assertRaises(Invalid):
                        prepare(result, artifacts, destination)
            payload['verified'][1] = payload['verified'][0]
            result.write_text(json.dumps(payload))
            with self.assertRaisesRegex(Invalid, 'duplicate verified source'):
                prepare(result, artifacts, destination)
            self.assertFalse(destination.exists())

    def test_concurrent_stage_has_one_writer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest, artifacts = build(root, 'complete')
            result, destination = root / 'result.json', root / 'publishable'
            result.write_text(json.dumps(check(manifest, artifacts)))

            def stage_once():
                try:
                    prepare(result, artifacts, destination)
                except FileExistsError:
                    return False
                return True

            with ThreadPoolExecutor(max_workers=4) as executor:
                outcomes = list(executor.map(lambda _: stage_once(), range(4)))
            self.assertEqual(outcomes.count(True), 1)
            self.assertEqual(len(list(destination.glob('*.xml'))), 3)

    def test_installed_stage_preserves_failing_reports_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest, artifacts = build(root, 'reported_failure')
            payload = check(manifest, artifacts)
            self.assertEqual(payload['exit_code'], 1)
            result = root / 'result.json'
            result.write_text(json.dumps(payload))
            destination = root / 'publishable'
            args = [sys.executable, '-m', 'shardcheck', 'stage', str(result),
                    str(artifacts), str(destination)]
            stage = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(stage.returncode, 0, stage.stderr)
            before = {p.name: p.read_bytes() for p in destination.iterdir()}
            self.assertEqual(len(before), 3)
            self.assertTrue(any(b'<failure' in data for data in before.values()))
            stage = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(stage.returncode, 3, stage.stderr)
            self.assertEqual(before, {p.name: p.read_bytes() for p in destination.iterdir()})


    def test_stage_reports_invalid_json_without_creating_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result, destination = root / 'result.json', root / 'publishable'
            result.write_text('{"version":' + '9' * 5000 + '}', encoding='utf-8')
            run = subprocess.run([sys.executable, '-m', 'shardcheck', 'stage', str(result),
                                  str(root), str(destination)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 3, run.stderr)
            self.assertIn('JSON integer exceeds 20 digits', run.stderr)
            self.assertFalse(destination.exists())

    def test_installed_module_demo(self):
        result = subprocess.run([sys.executable, str(ROOT / 'examples/demo.py')], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('INCOMPLETE 1/3', result.stdout)
        self.assertIn('Partial rerun with explicit carry-forward', result.stdout)
