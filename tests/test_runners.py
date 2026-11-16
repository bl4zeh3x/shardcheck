"""Real runner-generated files, from self-authored samples. Not user validation."""
from pathlib import Path
import unittest
from shardcheck.core import junit


class RunnerCompatibility(unittest.TestCase):
    def test_pytest_and_node_generated_reports(self):
        for path in sorted((Path(__file__).parent / 'runner_reports').glob('*.xml')):
            with self.subTest(runner=path.name):
                self.assertEqual(junit(path.read_bytes()),
                                 dict(tests=3, passed=1, failures=1, errors=0, skipped=1))
