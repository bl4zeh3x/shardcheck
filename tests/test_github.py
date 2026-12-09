import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from shardcheck.core import Invalid
from shardcheck.github import expected_manifest

MAPPING = ['shard1=unit', 'shard2=integration']
JOB = dict(result='success', outputs=dict(attempt='1'))
ENV = dict(GITHUB_RUN_ID='12', GITHUB_SHA='a' * 40)


class GitHubManifestTests(unittest.TestCase):
    def make(self, second=None, mapping=MAPPING):
        needs = dict(shard1=JOB)
        if second is not None:
            needs['shard2'] = second
        return expected_manifest(mapping, dict(ENV, SHARDCHECK_NEEDS=json.dumps(needs)))

    def test_keeps_retained_attempt_and_accepts_failure_with_output(self):
        manifest = self.make(dict(result='failure', outputs=dict(attempt='2')))
        self.assertEqual([1, 2], [row['attempt'] for row in manifest['shards']])

    def test_workflow_attempt_bounds_job_outputs_without_rejecting_retained_jobs(self):
        needs = dict(shard1=JOB, shard2=dict(result='failure', outputs=dict(attempt='2')))
        env = dict(ENV, SHARDCHECK_NEEDS=json.dumps(needs), GITHUB_RUN_ATTEMPT='2')
        manifest = expected_manifest(MAPPING, env)
        self.assertEqual([1, 2], [row['attempt'] for row in manifest['shards']])
        with self.assertRaisesRegex(Invalid, 'after workflow attempt 1'):
            expected_manifest(MAPPING, dict(env, GITHUB_RUN_ATTEMPT='1'))
        with self.assertRaisesRegex(Invalid, 'invalid GITHUB_RUN_ATTEMPT'):
            expected_manifest(MAPPING, dict(env, GITHUB_RUN_ATTEMPT=''))

    def test_manifest_fails_closed_on_missing_cancelled_or_skipped_job(self):
        for record in (None, dict(JOB, result='cancelled'), dict(JOB, result='skipped')):
            with self.subTest(record=record), self.assertRaisesRegex(Invalid, 'shard2'):
                self.make(record)

    def test_invalid_attempts_and_duplicate_bindings(self):
        for value in ('', '0', 'x', '²', '2147483648', 2):
            with self.subTest(value=value), self.assertRaises(Invalid):
                self.make(dict(result='success', outputs=dict(attempt=value)))
        for bindings in (['shard1=unit', 'shard1=integration'], ['shard1=x', 'shard2=x'],
                         ['shard1'], ['shard1=']):
            with self.subTest(bindings=bindings), self.assertRaises(Invalid):
                self.make(JOB, bindings)

    def test_reports_missing_workflow_identity(self):
        for key in ENV:
            env = dict(ENV, SHARDCHECK_NEEDS=json.dumps(dict(shard1=JOB)))
            del env[key]
            with self.subTest(key=key), self.assertRaisesRegex(Invalid, key):
                expected_manifest(['shard1=unit'], env)

    def test_duplicate_needs_member_is_refused(self):
        with self.assertRaisesRegex(Invalid, 'duplicate JSON key'):
            expected_manifest(MAPPING, dict(ENV, SHARDCHECK_NEEDS='{"shard1":{},"shard1":{}}'))

    def test_needs_json_rejects_oversized_integer(self):
        raw = '{"shard1":' + '9' * 5000 + '}'
        with self.assertRaisesRegex(Invalid, 'JSON integer exceeds 20 digits'):
            expected_manifest(MAPPING, dict(ENV, SHARDCHECK_NEEDS=raw))

    def test_command_does_not_create_failed_manifest_or_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / 'expected.json'
            args = [sys.executable, '-m', 'shardcheck', 'github-manifest', str(output),
                    '--shard', 'shard1=unit']
            env = dict(os.environ, **ENV, SHARDCHECK_NEEDS='{}')
            result = subprocess.run(args, capture_output=True, text=True, env=env)
            self.assertEqual(result.returncode, 3)
            self.assertIn('absent from needs', result.stderr)
            self.assertFalse(output.exists())
            env['SHARDCHECK_NEEDS'] = json.dumps(dict(shard1=JOB))
            subprocess.run(args, env=env, check=True)
            before = output.read_bytes()
            result = subprocess.run(args, capture_output=True, text=True, env=env)
            self.assertEqual(result.returncode, 3)
            self.assertEqual(before, output.read_bytes())
