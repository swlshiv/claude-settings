// The node:test form of testing/shards.py: splits one test file's cases into shards by an environment variable, `<var>=<i>/<n>`.
//
//   import { test as everyCase } from "node:test";
//   import { shardCases } from "../../../testing/shards.mjs";
//   const { test, done } = shardCases(everyCase, "PAGE_SHARD");
//   ... every test(...) of the file ...
//   done();   // the file's last line
//
// With var unset every case is registered. With var=<i>/<n> every n-th case from index i-1 is, in registration order, so the n shards are
// disjoint and together hold every case. A bad value, or a shard with no case, throws an error that names var, so the file fails.
// node's own --test-shard splits a list of files, not the cases of one file.
export function shardCases(test, name, value = process.env[name] || "") {
  if (value === "") return { test, done: () => {} };
  const m = /^([1-9][0-9]*)\/([1-9][0-9]*)$/.exec(value);
  if (!m || Number(m[1]) > Number(m[2])) throw new Error(`${name}="${value}": want <i>/<n> with 1 <= i <= n. Nothing ran.`);
  const [i, n] = [Number(m[1]), Number(m[2])];
  let seen = 0, kept = 0;
  return {
    test: (...args) => {
      if (seen++ % n !== i - 1) return undefined;
      kept++;
      return test(...args);
    },
    // The count a reader sums across the shards to see none dropped.
    done: () => {
      if (!kept) throw new Error(`${name}="${value}": this shard holds no case. Nothing ran.`);
      console.error(`${name}=${value}: ${kept} of ${seen} cases run in this shard`);
    },
  };
}
