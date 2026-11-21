// Minimal runnable producer for the integration demonstration. Replace with real tests.
import test from 'node:test';
import assert from 'node:assert/strict';
const shard = Number(process.env.SHARD);
assert.ok([1, 2, 3].includes(shard));
for (let i = 0; i < 10; i++) {
  test(`shard-${shard}/case-${i}`, () => {
    assert.equal((shard + i) - i, shard);
  });
}

const scenario = process.env.SCENARIO;
const attempt = Number(process.env.GITHUB_RUN_ATTEMPT);
if (shard === 3 && (scenario === 'failing' ||
    (['repair', 'stale'].includes(scenario) && attempt === 1))) {
  test('controlled failing test', () => assert.fail('controlled failure'));
}
