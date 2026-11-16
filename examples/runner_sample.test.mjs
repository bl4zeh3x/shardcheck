import test from 'node:test';
import assert from 'node:assert/strict';
test('passing test', () => assert.equal(2 + 2, 4));
test('failing test', () => assert.equal('observed', 'expected'));
test.skip('skipped test', () => {});
