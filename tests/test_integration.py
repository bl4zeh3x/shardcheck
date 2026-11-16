import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from shardcheck.core import check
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
        from shardcheck.core import Invalid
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
            (artifacts / 'shard-1/report.xml').write_text('<testsuite/>')
            with self.assertRaises(Invalid):
                prepare(result, artifacts, root / 'publishable')

    def test_installed_module_demo(self):
        result = subprocess.run([sys.executable, str(ROOT / 'examples/demo.py')], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('INCOMPLETE 1/3', result.stdout)
        self.assertIn('Partial rerun with explicit carry-forward', result.stdout)
