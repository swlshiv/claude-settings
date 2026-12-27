// Reads JavaScript and TypeScript for lint/shared_picker.py. Stdin: {"root", "files", "checked"}. Stdout: one JSON object,
// {file: {strings, reads, broken}}. `strings` are the string literals outside comments, regex literals and template
// text, plus the path that ends a template after one `${ }`, such as `${root}worker/index.mjs`. `reads` are the entries of the `// reads:` comments alone on their line. `broken` is set for a `checked` .js,
// .mjs or .cjs file that does not parse, and `unreadable` for a file that cannot be read.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import vm from 'node:vm';
import { blankComments, blankCommentsAndStrings } from '../skills/plain-english-map/scripts/lib/source-text.mjs';

// The blanked form keeps each quote and offset, and no quote survives inside a comment, string or template. JSX text is
// kept as written.
function strings(src, file, out) {
  const blank = blankCommentsAndStrings(src, file);
  for (let i = 0; i < blank.length; i++) {
    const quote = blank[i];
    if (quote !== '"' && quote !== "'" && quote !== '`') continue;
    let end = i + 1;
    while (end < blank.length && blank[end] !== quote && (quote === '`' || blank[end] !== '\n')) end++;
    if (quote === '`') {
      const text = src.slice(i + 1, end);
      substitutions(text, file, out);
      // A path joined to a root: the folder in the substitution, the file in the text.
      const joined = /^\$\{[\w.]+\}\/?((?:[\w.@-]+\/)+[\w.@-]+\.\w+)$/.exec(text);
      if (joined) out.push(joined[1]);
    }
    else out.push(src.slice(i + 1, end));
    i = end;
  }
  return out;
}

// The code inside each `${ }` of a template's text.
function substitutions(text, file, out) {
  for (let i = 0; i < text.length; i++) {
    if (text[i] === '\\') { i++; continue; }
    if (text[i] !== '$' || text[i + 1] !== '{') continue;
    const rest = text.slice(i + 2);
    const blank = blankCommentsAndStrings(rest, file);
    let depth = 0;
    let end = 0;
    for (; end < blank.length; end++) {
      if (blank[end] === '{') depth++;
      else if (blank[end] === '}' && depth-- === 0) break;
    }
    strings(rest.slice(0, end), file, out);
    i += 2 + end;
  }
}

function declared(src, file) {
  if (!src.includes('reads:')) return []; // no entry can be there, and a scan costs as much as reading the strings
  const blank = blankComments(src, file);
  const out = [];
  for (let i = 0; i < src.length; i++) {
    if (src[i] !== '/' || blank[i] !== ' ') continue;
    if (src[i + 1] === '*') {
      const end = src.indexOf('*/', i + 2);
      i = end < 0 ? src.length : end + 1;
      continue;
    }
    if (src[i + 1] !== '/') continue;
    let end = src.indexOf('\n', i);
    if (end < 0) end = src.length;
    const text = src.slice(i + 2, end).trim();
    if (src.slice(src.lastIndexOf('\n', i) + 1, i).trim() === '' && text.startsWith('reads:')) {
      out.push(...text.slice('reads:'.length).split(/\s+/).filter(Boolean));
    }
    i = end;
  }
  return out;
}

// A .js file may be a module or a CommonJS script, so it is broken only when it is neither.
function parses(src, file) {
  const attempts = [
    () => new vm.SourceTextModule(src),
    () => new vm.Script(`(function (exports, require, module, __filename, __dirname) {${src.replace(/^#!.*/, '')}\n})`),
  ];
  return attempts.slice(file.endsWith('.mjs') ? 0 : file.endsWith('.cjs') ? 1 : 0, file.endsWith('.mjs') ? 1 : 2)
    .some((attempt) => { try { attempt(); return true; } catch { return false; } });
}

const { root, files, checked } = JSON.parse(readFileSync(0, 'utf8'));
const toCheck = new Set(checked);
const out = {};
for (const file of files) {
  let src;
  try { src = readFileSync(join(root, file), 'utf8'); } catch {
    out[file] = { strings: [], reads: [], unreadable: true };
    continue;
  }
  const found = file.endsWith('.swift') ? [] : strings(src, file, []);
  // A quote in JSX text looks like a string opener, so every quote pair on a line counts too: wider, never narrower.
  if (/\.[jt]sx$/.test(file)) for (const match of blankComments(src, file).matchAll(/(?=(["'`])(.*?)\1)/g)) found.push(match[2]);
  out[file] = {
    strings: found,
    reads: declared(src, file),
    broken: toCheck.has(file) && /\.[mc]?js$/.test(file) && !parses(src, file),
  };
}
process.stdout.write(JSON.stringify(out));
