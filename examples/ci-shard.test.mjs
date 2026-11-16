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
