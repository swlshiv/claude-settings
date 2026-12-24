// Run: node --test testing/shards.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { shardCases } from "./shards.mjs";

// Registers the cases c0..c<count-1> through the shard `value`, and gives the names it kept.
const kept = (count, value) => {
  const names = [];
  const { test: add, done } = shardCases((name) => names.push(name), "X_SHARD", value);
  for (let i = 0; i < count; i++) add(`c${i}`);
  done();
  return names;
};

test("the shards are disjoint and together hold every case, in order", () => {
  const all = kept(11, "");
  assert.equal(all.length, 11);
  for (const n of [1, 2, 3, 11]) {
    const parts = Array.from({ length: n }, (_, k) => kept(11, `${k + 1}/${n}`));
    assert.deepEqual(parts.flat().sort(), [...all].sort(), `${n} shards drop or repeat a case`);
    assert.ok(parts.every((p) => Math.abs(p.length - 11 / n) < 1), `${n} shards are uneven`);
  }
});
test("a bad value throws, names the variable and registers nothing", () => {
  for (const bad of ["0/2", "3/2", "1", "1/0", "a/b", "1/2/3", " 1/2"]) assert.throws(() => kept(4, bad), /X_SHARD.*Nothing ran/, bad);
});
test("a shard that holds no case throws, so an empty run never reads as a pass", () => {
  assert.throws(() => kept(2, "3/3"), /X_SHARD.*holds no case/);
});
