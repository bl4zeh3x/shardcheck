"""A seeded independent identity-selection oracle, with generated artifact layouts."""
import itertools
import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from shardcheck import core
from fixtures import COMMIT, artifact, write_json


class SelectionModelTests(unittest.TestCase):
    def test_generated_attempt_and_duplicate_combinations(self):
        rng = random.Random(271828)
        for scenario in range(128):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                reports = root / 'reports'
                reports.mkdir()
                required = [rng.randint(1, 3) for _ in range(3)]
                present = [[rng.randint(1, 3) for _ in range(rng.randint(0, 4))] for _ in range(3)]
                expected_complete = all(attempts.count(target) == 1 and all(a <= target for a in attempts)
                                        for target, attempts in zip(required, present))
                spec = dict(version=1, run='1234', commit=COMMIT,
                            shards=[dict(shard=f'slot/{i}', attempt=target, allow_empty=False)
                                    for i, target in enumerate(required)])
                write_json(root / 'manifest.json', spec)
                for i, attempts in enumerate(present):
                    for j, attempt in enumerate(attempts):
                        artifact(reports, f'artifact-{i}-{j}', f'slot/{i}', attempt=attempt)
                result = core.check(root / 'manifest.json', reports)
                self.assertEqual(result['complete'], expected_complete)
                self.assertEqual(result['exit_code'], 0 if expected_complete else 2)
                original = core.entries
                with patch.object(core, 'entries', side_effect=lambda p, n: list(reversed(original(p, n)))):
                    self.assertEqual(result, core.check(root / 'manifest.json', reports))

    def test_oversized_report_is_rejected_before_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'sparse.xml'
            with path.open('wb') as stream:
                stream.truncate(core.MAX_REPORT + 1)
            with patch.object(Path, 'open', side_effect=AssertionError('must not open oversized file')):
                with self.assertRaises(core.Invalid):
                    core.read_bytes(path, core.MAX_REPORT)
