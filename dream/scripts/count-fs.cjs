/**
 * count-fs.cjs - a test preload (node --require) that counts what a process reads under one store folder.
 *
 * COUNT_FS_STORE names the store folder and COUNT_FS_OUT the JSON file written at exit: opens, reads and bytes per path
 * (relative to the store; `.git` and `commondir` by name). Paths outside the store are ignored. Every asynchronous or
 * streaming way to read a counted path throws, so the process can only read through openSync, readSync and readFileSync.
 */
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const { syncBuiltinESMExports } = require('node:module');

const store = process.env.COUNT_FS_STORE ? path.resolve(process.env.COUNT_FS_STORE) + path.sep : null;
const out = process.env.COUNT_FS_OUT;
const files = {};
const open = new Map();

function relative(p) {
  if (typeof p !== 'string' && !(p instanceof URL) && !Buffer.isBuffer(p)) return null;
  const full = path.resolve(p instanceof URL ? p.pathname : String(p));
  if (store && full.startsWith(store)) return full.slice(store.length);
  const base = path.basename(full);
  return base === '.git' || base === 'commondir' ? base : null;
}

const entry = (name) => (files[name] ??= { opens: 0, reads: 0, bytes: 0, fstats: 0 });

function forbid(name) {
  const original = fs[name];
  fs[name] = function (p, ...rest) {
    if (relative(p) !== null) throw new Error(`count-fs: ${name} is not allowed on a store path`);
    return original.call(this, p, ...rest);
  };
}

if (store && out) {
  const { openSync, readSync, readFileSync, fstatSync, closeSync } = fs;
  fs.openSync = function (p, ...rest) {
    const fd = openSync.call(this, p, ...rest);
    const name = relative(p);
    if (name !== null) {
      open.set(fd, name);
      entry(name).opens += 1;
    }
    return fd;
  };
  fs.readSync = function (fd, ...rest) {
    const n = readSync.call(this, fd, ...rest);
    if (open.has(fd)) {
      const e = entry(open.get(fd));
      e.reads += 1;
      e.bytes += n;
    }
    return n;
  };
  fs.readFileSync = function (p, ...rest) {
    const data = readFileSync.call(this, p, ...rest);
    const name = typeof p === 'number' ? open.get(p) ?? null : relative(p);
    if (name !== null) {
      const e = entry(name);
      e.opens += typeof p === 'number' ? 0 : 1;
      e.reads += 1;
      e.bytes += data.length;
    }
    return data;
  };
  fs.fstatSync = function (fd, ...rest) {
    if (open.has(fd)) entry(open.get(fd)).fstats += 1;
    return fstatSync.call(this, fd, ...rest);
  };
  fs.closeSync = function (fd, ...rest) {
    open.delete(fd);
    return closeSync.call(this, fd, ...rest);
  };
  for (const name of ['open', 'readFile', 'createReadStream']) forbid(name);
  for (const name of ['readFile', 'open']) {
    const original = fs.promises[name];
    fs.promises[name] = function (p, ...rest) {
      if (relative(p) !== null) throw new Error(`count-fs: promises.${name} is not allowed on a store path`);
      return original.call(this, p, ...rest);
    };
  }
  syncBuiltinESMExports();
  process.on('exit', () => fs.writeFileSync(out, JSON.stringify({ files })));
}
