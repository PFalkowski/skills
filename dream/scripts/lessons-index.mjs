/**
 * lessons-index.mjs - the lessons store format: keyword extraction, validation, the sorted index, lookup with checks.
 *
 * A store folder holds CURRENT (the live generation and the SHA-256 of its manifest) and generation folders gNNNNNN with
 * manifest.json, keys.idx (52-byte sorted keyword records, binary-searched), post.bin (lesson numbers), lessons.off
 * (12-byte entries: offset, rarest total, check) and lessons.dat (the lessons, one JSON line each, newest first).
 * A lookup reads only through positioned reads, so its cost grows with log K, never with the number of lessons.
 * Every record the lookup reads carries a check (the first 4 bytes of its SHA-256, little-endian). No dependencies.
 */

import { createHash } from 'node:crypto';
import fs from 'node:fs';
import { join } from 'node:path';

export const KEY_WIDTH = 32;
export const KEY_RECORD = 52;
export const OFF_ENTRY = 12;
export const MAX_POSTINGS = 64;
export const MAX_CANDIDATES = 64;
export const MAX_LINE = 1024;
export const MAX_LESSONS = 20000;
export const MAX_FIXED = 4096;
export const MAX_TERMS = 64;
export const MAX_KEYWORDS = 8;
export const MAX_RARE = 3;
export const MAX_BRANCHES = 40;
export const FILES = ['keys.idx', 'post.bin', 'lessons.off', 'lessons.dat'];
export const DAMAGE_LINE = 'dream-lessons: the lessons index failed a check and was not used; run lessons.mjs check';

export class Refusal extends Error {}
export class Damage extends Error {}
export class Missing extends Error {}

export const STOPWORDS = new Set(`a about above after again against all also am an and any are as at be because been before being below between
both but by can could did do does doing down during each few for from further had has have having he her here hers herself him himself his how i
if in into is it its itself just me more most my myself no nor not now of off on once only or other our ours ourselves out over own same she should
so some such than that the their theirs them themselves then there these they this those through to too under until up very was we were what
when where which while who whom why will with would you your yours yourself yourselves please need make want write file thanks thank hey hello
hi okay yes let get got put use used using one two three like still onto via per whose don doesn didn isn aren wasn weren won cannot shall may
might must ever every many much another anything something nothing everything someone thing things kind sure quick`.split(/\s+/));

const COMMON = new Set(`able access account action add address agent answer app application area argument array article ask auth backend backup base
best better big block body book bot box branch break browser bug build button cache call case cause change character check class clean clear cli client
clone close cloud code column command comment commit common company compare compile complete component computer config configuration configure connect
connection console container content context copy core correct cost count create credential current customer cut daily dashboard data database date day
debug default define delete deploy deployment describe description design dev develop developer development device diff different directory disk doc
docker document documentation domain done download draft drive edit editor email enable end endpoint engine entry environment error event exact example
exist exit expect explain export extra fail failure fast feature fetch field filter final find fine finish first fix flag flow folder follow font form
format frontend full function general generate git github give good graph great group guide handle hard head header help high home hook host hour html
idea image implement import improve include index info information input install instance interface internal issue item java javascript job json keep
key keyword kind know label language large last latest layout lesson level library limit line link linux list little load local lock log login logic long
look low machine main manage manager map mark markdown match mean memory menu merge message method minute miss mode model module money month move name
native network new next node note number object old open operation option order output package page parse part pass password patch path pattern people
person phone place plan platform play plugin point policy pool port post previous print private problem process product production profile program
project prompt proper public pull push python query question queue read ready real reason record reference refactor region release remote remove rename
replace report repo repository request require research response rest result return review right role root route row rule run safe sample save scale
schedule schema scope screen script search second secret section secure security see select send server service session set setting setup share shell
short show simple site size skill small software solution source space spec speed sql stack staging standard start state status step stop storage store
story string structure style subject success suggest summary support switch system table tag target task team template term terminal test testing text
theme thought ticket time timeout title today token tomorrow tool top total track try type typescript understand unit update upgrade upload url user
username valid value variable verify version video view wait warning watch way web website week window word work worker workflow world wrong xml yaml
year yesterday zip zone`.split(/\s+/).map(fold));

const KEYWORD = /^[a-z0-9-]{3,32}$/;
const CONTROL = new RegExp('[\\u0000-\\u001f\\u007f-\\u009f\\u2028\\u2029]');
const SECRET_PREFIX = /(?<![A-Za-z0-9_-])(?:sk-|ghp_|gho_|github_pat_|xox[abposr]-|AKIA[0-9A-Z]{16}|-----BEGIN)/;
const HEX_RUN = /[0-9a-fA-F]{32,}/;
const TOKEN_RUN = /[A-Za-z0-9+/=_-]{32,}/g;
const ID = /^[0-9a-f]{12}$/;
const GENERATION = /^g\d{6}$/;
const CURRENT_LINE = /^(g\d{6}) ([0-9a-f]{64})\n$/;

export const sha256 = (buffer) => createHash('sha256').update(buffer).digest('hex');
export const check4 = (buffer) => createHash('sha256').update(buffer).digest().readUInt32LE(0);
const u32 = (n) => {
  const b = Buffer.alloc(4);
  b.writeUInt32LE(n);
  return b;
};
const recordCheck = (record, rarest) => check4(Buffer.concat([record, u32(rarest)]));
const utcDay = () => new Date().toISOString().slice(0, 10);

function fold(token) {
  return token.length >= 5 && token.endsWith('s') && !token.endsWith('ss') ? token.slice(0, -1) : token;
}

export function terms(text) {
  const normal = String(text).slice(0, 32768).normalize('NFKC').toLowerCase().replace(/[^a-z0-9-]/g, ' ');
  const out = [];
  const seen = new Set();
  const add = (raw) => {
    const token = raw.replace(/^-+|-+$/g, '');
    if (token.length < 3 || token.length > 32 || STOPWORDS.has(token)) return;
    const folded = fold(token);
    if (STOPWORDS.has(folded) || seen.has(folded)) return;
    seen.add(folded);
    out.push(folded);
  };
  for (const word of normal.split(/\s+/)) {
    const token = word.replace(/^-+|-+$/g, '');
    if (!token) continue;
    add(token);
    if (token.includes('-')) for (const part of token.split('-')) if (part) add(part);
  }
  return out.slice(0, MAX_TERMS);
}

export const lessonId = (termList) => sha256([...termList].sort().join(' ')).slice(0, 12);

export function secretLike(text) {
  if (SECRET_PREFIX.test(text) || HEX_RUN.test(text)) return true;
  for (const [run] of text.matchAll(TOKEN_RUN)) {
    const slashes = [...run].filter((c) => c === '/').length;
    if (/\d/.test(run) && /[A-Z]/.test(run) && /[a-z]/.test(run) && slashes * 16 < run.length) return true;
  }
  return false;
}

const chars = (s) => [...s].length;

function normalize(input, day) {
  if (!input || typeof input !== 'object' || Array.isArray(input)) throw new Refusal('a lesson must be a JSON object');
  const { subject, rule, source, keywords, replaces } = input;
  if (typeof subject !== 'string' || !subject.trim()) throw new Refusal('subject must be 1 to 80 characters');
  if (typeof rule !== 'string' || !rule.trim()) throw new Refusal('rule must be 1 to 240 characters');
  for (const [name, text] of [['subject', subject], ['rule', rule]]) {
    if (CONTROL.test(text)) throw new Refusal(`${name} holds a newline or control character`);
    if (/[<>]/.test(text)) throw new Refusal(`${name} holds an angle bracket, which could imitate markup`);
  }
  if (chars(subject) > 80) throw new Refusal('subject is longer than 80 characters');
  if (chars(rule) > 240) throw new Refusal('rule is longer than 240 characters');
  if (source !== 'user' && source !== 'derived') throw new Refusal('source must be user or derived');
  if (keywords !== undefined && !Array.isArray(keywords)) throw new Refusal('keywords must be a list');
  if (replaces !== undefined && !ID.test(String(replaces))) throw new Refusal('replaces must be a lesson id of 12 hex characters');
  const own = terms(subject);
  if (own.length < 1 || own.length > MAX_KEYWORDS) throw new Refusal(`the subject must give 1 to 8 terms, it gave ${own.length}`);
  const all = [...own];
  for (const raw of keywords ?? []) {
    if (typeof raw !== 'string') throw new Refusal('a keyword must be a string');
    const word = fold(raw.normalize('NFKC').toLowerCase().trim().replace(/^-+|-+$/g, ''));
    if (!KEYWORD.test(word)) throw new Refusal(`keyword "${raw.slice(0, 40)}" must be 3 to 32 characters from a-z, 0-9 and -`);
    if (STOPWORDS.has(word)) throw new Refusal(`keyword "${word}" is a stopword`);
    if (!all.includes(word)) all.push(word);
  }
  if (all.length > MAX_KEYWORDS) throw new Refusal(`a lesson holds at most 8 keywords, this one has ${all.length}`);
  if ([subject, rule, ...all].some(secretLike)) throw new Refusal('the lesson holds a secret-like string');
  const lesson = { id: lessonId(own), subject, keywords: all, rule, source, day };
  if (Buffer.byteLength(JSON.stringify(lesson)) + 1 > MAX_LINE) throw new Refusal(`a lesson line is limited to ${MAX_LINE.toLocaleString('en-US')} bytes`);
  return { lesson, set: new Set(own), replaces };
}

const setKey = (set) => [...set].sort().join(' ');

function overlap(set, bySet, index, map) {
  const items = [...set].sort();
  for (let mask = 1; mask < (1 << items.length) - 1; mask++) {
    const sub = items.filter((_, i) => mask & (1 << i));
    if (bySet.has(sub.join(' '))) return bySet.get(sub.join(' '));
  }
  const smallest = items.map((t) => index.get(t) ?? new Set()).sort((a, b) => a.size - b.size)[0];
  for (const id of smallest ?? []) {
    const other = map.get(id).set;
    if (other.size > set.size && items.every((t) => other.has(t))) return id;
  }
  return null;
}

export function addLessons(live, inputs, day = utcDay()) {
  const map = new Map();
  const index = new Map();
  const bySet = new Map();
  const put = (lesson, set) => {
    map.set(lesson.id, { lesson, set });
    bySet.set(setKey(set), lesson.id);
    for (const t of set) {
      if (!index.has(t)) index.set(t, new Set());
      index.get(t).add(lesson.id);
    }
  };
  const drop = (id) => {
    const entry = map.get(id);
    map.delete(id);
    bySet.delete(setKey(entry.set));
    for (const t of entry.set) index.get(t).delete(id);
  };
  for (const lesson of [...live].reverse()) put(lesson, new Set(terms(lesson.subject)));
  const ids = [];
  inputs.forEach((input, n) => {
    try {
      const { lesson, set, replaces } = normalize(input, day);
      if (replaces !== undefined) {
        if (!map.has(replaces)) throw new Refusal(`replaces names no live lesson: ${replaces}`);
        drop(replaces);
      }
      if (map.has(lesson.id)) drop(lesson.id);
      const clash = overlap(set, bySet, index, map);
      if (clash) throw new Refusal(`the subject overlaps live lesson ${clash} (${map.get(clash).lesson.subject}): name it in replaces to replace it`);
      put(lesson, set);
      if (map.size > MAX_LESSONS) throw new Refusal('a store holds at most 20,000 lessons');
      ids.push(lesson.id);
    } catch (err) {
      if (err instanceof Refusal) err.message = `line ${n + 1}: ${err.message}`;
      throw err;
    }
  });
  return { lessons: [...map.values()].map((e) => e.lesson).reverse(), ids };
}

const lessonShape = (l) =>
  l && typeof l === 'object' && ID.test(l.id) && typeof l.subject === 'string' && typeof l.rule === 'string' &&
  Array.isArray(l.keywords) && l.keywords.length >= 1 && l.keywords.length <= MAX_KEYWORDS && l.keywords.every((k) => KEYWORD.test(k)) &&
  (l.source === 'user' || l.source === 'derived') && typeof l.day === 'string';

function buildFiles(lessons) {
  const postings = new Map();
  lessons.forEach((l, n) => {
    for (const k of new Set(l.keywords)) {
      if (!postings.has(k)) postings.set(k, []);
      postings.get(k).push(n);
    }
  });
  const keys = [...postings.keys()].sort();
  const keyBuf = Buffer.alloc(keys.length * KEY_RECORD);
  const posts = [];
  const totals = new Map();
  let postOffset = 0;
  keys.forEach((key, i) => {
    const list = postings.get(key);
    const stored = list.slice(0, MAX_POSTINGS);
    const body = Buffer.alloc(4 * stored.length);
    stored.forEach((n, j) => body.writeUInt32LE(n, 4 * j));
    const at = i * KEY_RECORD;
    keyBuf.write(key, at, 'latin1');
    keyBuf.writeUInt32LE(postOffset, at + 32);
    keyBuf.writeUInt32LE(stored.length, at + 36);
    keyBuf.writeUInt32LE(list.length, at + 40);
    keyBuf.writeUInt32LE(check4(body), at + 44);
    keyBuf.writeUInt32LE(check4(keyBuf.subarray(at, at + 48)), at + 48);
    posts.push(body);
    postOffset += body.length;
    totals.set(key, list.length);
  });
  const lines = lessons.map((l) => {
    const line = Buffer.from(`${JSON.stringify({ id: l.id, subject: l.subject, keywords: l.keywords, rule: l.rule, source: l.source, day: l.day })}\n`);
    if (line.length > MAX_LINE) throw new Refusal(`a lesson line is limited to ${MAX_LINE.toLocaleString('en-US')} bytes`);
    return line;
  });
  const off = Buffer.alloc((lessons.length + 1) * OFF_ENTRY);
  let at = 0;
  lessons.forEach((l, n) => {
    const rarest = Math.min(...[...new Set(l.keywords)].map((k) => totals.get(k)));
    off.writeUInt32LE(at, n * OFF_ENTRY);
    off.writeUInt32LE(rarest, n * OFF_ENTRY + 4);
    off.writeUInt32LE(recordCheck(lines[n], rarest), n * OFF_ENTRY + 8);
    at += lines[n].length;
  });
  off.writeUInt32LE(at, lessons.length * OFF_ENTRY);
  return { 'keys.idx': keyBuf, 'post.bin': Buffer.concat(posts), 'lessons.off': off, 'lessons.dat': Buffer.concat(lines), K: keys.length };
}

export const generationNames = (dir) => {
  try {
    return fs.readdirSync(dir).filter((n) => GENERATION.test(n)).sort().reverse();
  } catch {
    return [];
  }
};

function currentOf(dir) {
  try {
    const match = CURRENT_LINE.exec(fs.readFileSync(join(dir, 'CURRENT'), 'utf8'));
    return match ? { generation: match[1], hash: match[2] } : null;
  } catch {
    return null;
  }
}

export function buildGeneration(dir, lessons, { day = utcDay(), beforeSwitch, keepPrevious = true } = {}) {
  fs.mkdirSync(dir, { recursive: true, mode: 0o700 });
  const previous = currentOf(dir)?.generation;
  const number = (Number(generationNames(dir)[0]?.slice(1)) || 0) + 1;
  const name = `g${String(number).padStart(6, '0')}`;
  const folder = join(dir, name);
  const files = buildFiles(lessons);
  fs.mkdirSync(folder, { mode: 0o700 });
  const manifest = {
    format: 1,
    generation: number,
    built: day,
    lessons: lessons.length,
    keywords: files.K,
    widths: { key: KEY_RECORD, off: OFF_ENTRY },
    files: Object.fromEntries(FILES.map((f) => [f, { bytes: files[f].length, sha256: sha256(files[f]) }])),
  };
  const manifestBytes = Buffer.from(`${JSON.stringify(manifest)}\n`);
  for (const f of FILES) fs.writeFileSync(join(folder, f), files[f], { mode: 0o600 });
  fs.writeFileSync(join(folder, 'manifest.json'), manifestBytes, { mode: 0o600 });
  for (const f of FILES) {
    if (sha256(fs.readFileSync(join(folder, f))) !== manifest.files[f].sha256) throw new Error(`${f} did not read back as written`);
  }
  beforeSwitch?.();
  fs.writeFileSync(join(dir, 'CURRENT.tmp'), `${name} ${sha256(manifestBytes)}\n`, { mode: 0o600 });
  fs.renameSync(join(dir, 'CURRENT.tmp'), join(dir, 'CURRENT'));
  const keep = new Set([name, ...(keepPrevious && previous ? [previous] : [])]);
  for (const other of generationNames(dir)) if (!keep.has(other)) fs.rmSync(join(dir, other), { recursive: true, force: true });
  return { generation: name, lessons: lessons.length, keywords: files.K, height: Math.ceil(Math.log2(files.K + 1)) };
}

export function fsReader() {
  const reader = {
    reads: 0,
    bytes: 0,
    open(path) {
      try {
        return { fd: fs.openSync(path, 'r'), path };
      } catch (err) {
        if (err.code === 'ENOENT') throw new Missing(path);
        throw err;
      }
    },
    size: (handle) => fs.fstatSync(handle.fd).size,
    read(handle, length, position) {
      const buffer = Buffer.alloc(length);
      let got = 0;
      while (got < length) {
        const n = fs.readSync(handle.fd, buffer, got, length - got, position + got);
        reader.reads += 1;
        reader.bytes += n;
        if (n === 0) break;
        got += n;
      }
      return buffer.subarray(0, got);
    },
    close: (handle) => fs.closeSync(handle.fd),
  };
  return reader;
}

function readSmall(reader, path) {
  const handle = reader.open(path);
  try {
    const size = reader.size(handle);
    if (size > MAX_FIXED) throw new Damage(`${path} is larger than ${MAX_FIXED} bytes`);
    return reader.read(handle, size, 0);
  } finally {
    reader.close(handle);
  }
}

function manifestProblem(m, name) {
  if (!m || typeof m !== 'object' || m.format !== 1 || m.generation !== Number(name.slice(1))) return 'the manifest names another generation or format';
  if (!Number.isInteger(m.lessons) || m.lessons < 0 || !Number.isInteger(m.keywords) || m.keywords < 0) return 'the manifest counts are wrong';
  for (const f of FILES) {
    const e = m.files?.[f];
    if (!e || !Number.isInteger(e.bytes) || e.bytes < 0 || !/^[0-9a-f]{64}$/.test(e.sha256 ?? '')) return `the manifest entry for ${f} is wrong`;
  }
  if (m.files['keys.idx'].bytes !== m.keywords * KEY_RECORD) return 'keys.idx does not hold K records';
  if (m.files['lessons.off'].bytes !== (m.lessons + 1) * OFF_ENTRY) return 'lessons.off does not hold N+1 entries';
  return null;
}

function openGeneration(reader, dir) {
  let current;
  try {
    current = readSmall(reader, join(dir, 'CURRENT'));
  } catch (err) {
    if (!(err instanceof Missing)) throw err;
    if (generationNames(dir).length) throw new Damage('CURRENT is missing');
    return null;
  }
  const match = CURRENT_LINE.exec(current.toString('latin1'));
  if (!match) throw new Damage('CURRENT is malformed');
  const [, name, hash] = match;
  const manifestBytes = readSmall(reader, join(dir, name, 'manifest.json'));
  if (sha256(manifestBytes) !== hash) throw new Damage('the manifest does not match CURRENT');
  let manifest;
  try {
    manifest = JSON.parse(manifestBytes.toString('utf8'));
  } catch {
    throw new Damage('the manifest is not JSON');
  }
  const problem = manifestProblem(manifest, name);
  if (problem) throw new Damage(problem);
  const handles = new Map();
  const file = (f) => {
    if (!handles.has(f)) {
      const handle = reader.open(join(dir, name, f));
      handles.set(f, handle);
      if (reader.size(handle) !== manifest.files[f].bytes) throw new Damage(`${f} has the wrong size`);
    }
    return handles.get(f);
  };
  return { name, manifest, file, close: () => handles.forEach((h) => reader.close(h)) };
}

function readKey(reader, gen, index) {
  const rec = reader.read(gen.file('keys.idx'), KEY_RECORD, index * KEY_RECORD);
  if (rec.length !== KEY_RECORD || check4(rec.subarray(0, 48)) !== rec.readUInt32LE(48)) throw new Damage('a key record failed its check');
  const key = rec.subarray(0, KEY_WIDTH).toString('latin1');
  const term = key.replace(/\0+$/, '');
  if (!KEYWORD.test(term) || key !== term.padEnd(KEY_WIDTH, '\0')) throw new Damage('a key record holds a bad keyword');
  return { term, total: rec.readUInt32LE(40), stored: rec.readUInt32LE(36), offset: rec.readUInt32LE(32), check: rec.readUInt32LE(44) };
}

function searchKey(reader, gen, term) {
  let lo = 0;
  let hi = gen.manifest.keywords;
  let before = null;
  let after = null;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    const record = readKey(reader, gen, mid);
    const name = record.term;
    if ((before !== null && name <= before) || (after !== null && name >= after)) throw new Damage('key records are out of order');
    if (name === term) return record;
    if (term < name) {
      hi = mid;
      after = name;
    } else {
      lo = mid + 1;
      before = name;
    }
  }
  return { term, before, after, index: lo };
}

function readPostings(reader, gen, hit) {
  const { stored, total, offset } = hit;
  const sane = stored >= 1 && total >= stored && (total > MAX_POSTINGS ? stored === MAX_POSTINGS : stored === total);
  if (!sane || offset + 4 * stored > gen.manifest.files['post.bin'].bytes) throw new Damage('a key record holds a bad posting list');
  const body = reader.read(gen.file('post.bin'), 4 * stored, offset);
  if (body.length !== 4 * stored || check4(body) !== hit.check) throw new Damage('a posting list failed its check');
  const numbers = [];
  for (let i = 0; i < stored; i++) {
    const n = body.readUInt32LE(4 * i);
    if (n >= gen.manifest.lessons || (i > 0 && n <= numbers[i - 1])) throw new Damage('a posting list holds a bad lesson number');
    numbers.push(n);
  }
  return numbers;
}

function fetchLesson(reader, gen, number) {
  const entry = reader.read(gen.file('lessons.off'), 2 * OFF_ENTRY, number * OFF_ENTRY);
  if (entry.length !== 2 * OFF_ENTRY) throw new Damage('lessons.off is too short');
  const start = entry.readUInt32LE(0);
  const rarest = entry.readUInt32LE(4);
  const stop = entry.readUInt32LE(OFF_ENTRY);
  if (!(start < stop) || stop - start > MAX_LINE || stop > gen.manifest.files['lessons.dat'].bytes) throw new Damage('a lessons.off entry is out of range');
  const record = reader.read(gen.file('lessons.dat'), stop - start, start);
  if (record.length !== stop - start || recordCheck(record, rarest) !== entry.readUInt32LE(8)) throw new Damage('a lesson record failed its check');
  let lesson;
  try {
    lesson = JSON.parse(record.toString('utf8'));
  } catch {
    throw new Damage('a lesson record is not JSON');
  }
  if (!lessonShape(lesson) || record[record.length - 1] !== 10) throw new Damage('a lesson record has a bad shape');
  return { lesson, rarest };
}

function lookupOnce(reader, dir, queryTerms) {
  const gen = openGeneration(reader, dir);
  if (!gen) return { empty: true, passing: [], misses: [], hits: [], candidates: 0 };
  try {
    const hits = [];
    const misses = [];
    for (const term of new Set(queryTerms)) {
      const found = searchKey(reader, gen, term);
      if ('total' in found) hits.push(found);
      else misses.push(found);
    }
    const order = [...hits].sort((a, b) => a.total - b.total);
    const candidates = [];
    const seen = new Set();
    for (const hit of order) {
      if (candidates.length >= MAX_CANDIDATES) break;
      for (const n of readPostings(reader, gen, hit)) {
        if (seen.has(n)) continue;
        seen.add(n);
        candidates.push(n);
        if (candidates.length >= MAX_CANDIDATES) break;
      }
    }
    const totals = new Map(hits.map((h) => [h.term, h.total]));
    const wanted = new Set(queryTerms);
    const passing = [];
    for (const number of candidates) {
      const { lesson, rarest } = fetchLesson(reader, gen, number);
      const matched = lesson.keywords.filter((k) => wanted.has(k));
      if (matched.some((k) => !totals.has(k))) throw new Damage('the index and a lesson disagree');
      const rare = matched.some((k) => totals.get(k) <= MAX_RARE && !COMMON.has(k));
      const several = matched.length >= 2 && (matched.some((k) => totals.get(k) === rarest) || terms(lesson.subject).every((t) => wanted.has(t)));
      if (rare || several || (lesson.keywords.length === 1 && matched.length === 1)) {
        passing.push({ number, lesson, matched, weight: matched.reduce((s, k) => s + 1 / totals.get(k), 0) });
      }
    }
    passing.sort((a, b) => b.matched.length - a.matched.length || b.weight - a.weight || a.number - b.number);
    return { generation: gen.name, lessons: gen.manifest.lessons, keywords: gen.manifest.keywords, hits, misses, candidates: candidates.length, passing };
  } finally {
    gen.close();
  }
}

function twice(read) {
  try {
    return read();
  } catch (err) {
    if (!(err instanceof Missing)) throw err;
  }
  try {
    return read();
  } catch (err) {
    if (err instanceof Missing) throw new Damage(`a file of the live generation is missing: ${err.message}`);
    throw err;
  }
}

export const lookup = (reader, dir, queryTerms) => twice(() => lookupOnce(reader, dir, queryTerms));

export function newest(reader, dir, limit) {
  return twice(() => {
    const gen = openGeneration(reader, dir);
    if (!gen) return { total: 0, lessons: [] };
    try {
      const total = gen.manifest.lessons;
      return { total, lessons: Array.from({ length: Math.min(total, limit) }, (_, n) => fetchLesson(reader, gen, n).lesson) };
    } finally {
      gen.close();
    }
  });
}

const PAST_KEYWORDS = '~';

export function browse(reader, dir, prefix) {
  return twice(() => {
    const gen = openGeneration(reader, dir);
    if (!gen) return { total: 0 };
    try {
      const end = (start) => searchKey(reader, gen, start + PAST_KEYWORDS).index;
      const found = searchKey(reader, gen, prefix);
      const exact = 'total' in found ? found : null;
      const last = end(prefix);
      const first = exact ? searchKey(reader, gen, `${prefix}\0`).index : found.index;
      const branches = [];
      for (let at = first; at < last; ) {
        const key = readKey(reader, gen, at);
        const branch = key.term.slice(0, prefix.length + 1);
        const next = last - first <= MAX_BRANCHES ? at + 1 : end(branch);
        if (next <= at) throw new Damage('key records are out of order');
        branches.push(next === at + 1 ? { keyword: key.term, lessons: key.total } : { prefix: branch, keywords: next - at });
        at = next;
      }
      const lessons = exact ? readPostings(reader, gen, exact).map((n) => fetchLesson(reader, gen, n).lesson) : [];
      return { total: gen.manifest.lessons, held: exact?.total ?? 0, lessons, branches };
    } finally {
      gen.close();
    }
  });
}

function tryRead(path) {
  try {
    return fs.readFileSync(path);
  } catch {
    return null;
  }
}

function tryManifest(dir, name, hash) {
  const bytes = tryRead(join(dir, name, 'manifest.json'));
  if (!bytes || bytes.length > MAX_FIXED || (hash && sha256(bytes) !== hash)) return null;
  try {
    const manifest = JSON.parse(bytes.toString('utf8'));
    return manifestProblem(manifest, name) ? null : manifest;
  } catch {
    return null;
  }
}

function fileProblems(dir, name, manifest) {
  const problems = [];
  for (const f of FILES) {
    const bytes = tryRead(join(dir, name, f));
    if (!bytes) problems.push(`${name}/${f} is missing`);
    else if (bytes.length !== manifest.files[f].bytes) problems.push(`${name}/${f} has the wrong size`);
    else if (sha256(bytes) !== manifest.files[f].sha256) problems.push(`${name}/${f} does not match its hash in the manifest`);
  }
  return problems;
}

function salvage(dir, name, manifest) {
  const off = tryRead(join(dir, name, 'lessons.off')) ?? Buffer.alloc(0);
  const dat = tryRead(join(dir, name, 'lessons.dat')) ?? Buffer.alloc(0);
  const lessons = [];
  const dropped = [];
  for (let n = 0; n < manifest.lessons; n++) {
    if ((n + 2) * OFF_ENTRY > off.length) {
      dropped.push(n + 1);
      continue;
    }
    const start = off.readUInt32LE(n * OFF_ENTRY);
    const rarest = off.readUInt32LE(n * OFF_ENTRY + 4);
    const stop = off.readUInt32LE((n + 1) * OFF_ENTRY);
    let lesson = null;
    if (start < stop && stop <= dat.length && stop - start <= MAX_LINE) {
      const record = dat.subarray(start, stop);
      if (recordCheck(record, rarest) === off.readUInt32LE(n * OFF_ENTRY + 8)) {
        try {
          lesson = JSON.parse(record.toString('utf8'));
        } catch {
          lesson = null;
        }
      }
    }
    if (lessonShape(lesson)) lessons.push(lesson);
    else dropped.push(n + 1);
  }
  return { lessons, dropped };
}

export function readLive(dir) {
  const result = { lessons: [], generation: null, fallback: false, dropped: [], notes: [], empty: false, unreadable: false };
  const names = generationNames(dir);
  const current = currentOf(dir);
  let chosen = null;
  let manifest = null;
  if (current) {
    manifest = tryManifest(dir, current.generation, current.hash);
    if (manifest) chosen = current.generation;
    else result.notes.push(`CURRENT or the manifest of ${current.generation} failed its check`);
  } else if (names.length) {
    result.notes.push('CURRENT is missing or malformed');
  }
  if (!chosen) {
    for (const name of names) {
      const m = tryManifest(dir, name, null);
      if (m && fileProblems(dir, name, m).length === 0) {
        chosen = name;
        manifest = m;
        result.fallback = true;
        result.notes.push(`using ${name}, the newest generation that matches its own manifest`);
        break;
      }
    }
  }
  if (!chosen) {
    result.empty = names.length === 0;
    result.unreadable = names.length > 0;
    return result;
  }
  result.generation = chosen;
  result.notes.push(...fileProblems(dir, chosen, manifest));
  const { lessons, dropped } = salvage(dir, chosen, manifest);
  result.lessons = lessons;
  result.dropped = dropped;
  return result;
}

export function checkStore(dir) {
  const live = readLive(dir);
  const problems = [...live.notes];
  if (live.unreadable) problems.push('no generation matches its own manifest');
  if (live.dropped.length) problems.push(`lesson lines failing their check: ${live.dropped.join(', ')}`);
  if (live.generation && !problems.some((p) => p.includes('keys.idx'))) {
    const keys = tryRead(join(dir, live.generation, 'keys.idx')) ?? Buffer.alloc(0);
    const post = tryRead(join(dir, live.generation, 'post.bin')) ?? Buffer.alloc(0);
    let previous = '';
    for (let at = 0; at + KEY_RECORD <= keys.length; at += KEY_RECORD) {
      const rec = keys.subarray(at, at + KEY_RECORD);
      const key = rec.subarray(0, KEY_WIDTH).toString('latin1').replace(/\0+$/, '');
      const body = post.subarray(rec.readUInt32LE(32), rec.readUInt32LE(32) + 4 * rec.readUInt32LE(36));
      if (check4(rec.subarray(0, 48)) !== rec.readUInt32LE(48) || key <= previous || check4(body) !== rec.readUInt32LE(44)) {
        problems.push(`key record ${at / KEY_RECORD + 1} (${key}) failed its check`);
      }
      previous = key;
    }
  }
  return { problems, live };
}
