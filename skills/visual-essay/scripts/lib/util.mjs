import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { createRequire } from 'node:module';
import { pathToFileURL, fileURLToPath } from 'node:url';

export const SKILL_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');

// A profile is a set of four templates plus a scaffold for one look.
// `flat` (unlit cut-out planes) lives in resources/templates and resources/scaffold.
// Every other profile is a folder resources/profiles/<name>/ with templates/, scaffold/ and profile.json.
// A new folder there becomes a profile without a change to this code.
const PROFILE_DIR = path.join(SKILL_DIR, 'resources', 'profiles');
const foundProfiles = () => { try { return fs.readdirSync(PROFILE_DIR).filter((n) => fs.existsSync(path.join(PROFILE_DIR, n, 'templates', 'design.md'))).sort(); } catch { return []; } };
export const PROFILES = ['flat', ...foundProfiles().filter((n) => n !== 'flat')];
export function profilePaths(name) {
  const base = path.join(SKILL_DIR, 'resources');
  return name === 'flat' || !PROFILES.includes(name)
    ? { templates: path.join(base, 'templates'), scaffold: path.join(base, 'scaffold') }
    : { templates: path.join(PROFILE_DIR, name, 'templates'), scaffold: path.join(PROFILE_DIR, name, 'scaffold') };
}

export const readIf = (p) => { try { return fs.readFileSync(p, 'utf8'); } catch { return null; } };
export const sha = (s) => crypto.createHash('sha256').update(s).digest('hex').slice(0, 16);
export const words = (s) => s.trim().split(/\s+/).filter(Boolean).length;
export const norm = (s) => s.replace(/\r\n?/g, '\n').split('\n').map((l) => l.replace(/\s+$/, '')).join('\n').trim();
export const rel = (root, p) => path.relative(root, path.resolve(root, p)).split(path.sep).join('/');

export function globMatch(pattern, name) {
  const a = pattern.split('.');
  const b = name.split('.');
  return a.length === b.length && a.every((seg, i) => seg === '*' || seg === b[i]);
}

export function writeFile(p, text) {
  fs.mkdirSync(path.dirname(p), { recursive: true });
  if (readIf(p) === text) return false;
  fs.writeFileSync(p, text);
  return true;
}

const SKIP_DIRS = new Set(['node_modules', '.git', '.essay', 'dist', 'build', 'review', 'handoff', '.agents', '.agent', '.vite']);
export function walkFiles(dir, exts, out = []) {
  let entries;
  try { entries = fs.readdirSync(dir, { withFileTypes: true }); } catch { return out; }
  for (const e of entries) {
    if (e.isDirectory()) { if (!SKIP_DIRS.has(e.name)) walkFiles(path.join(dir, e.name), exts, out); } else if (exts.includes(path.extname(e.name))) out.push(path.join(dir, e.name));
  }
  return out;
}

// Loads a package from the project, not from the skill folder. Returns null when it is not installed.
export async function projectImport(name, root) {
  try {
    const req = createRequire(path.join(root, 'package.json'));
    return await import(pathToFileURL(req.resolve(name)).href);
  } catch {
    return null;
  }
}

export function parseArgs(argv) {
  const flags = {};
  const rest = [];
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith('--')) {
      const eq = a.indexOf('=');
      if (eq > 0) flags[a.slice(2, eq)] = a.slice(eq + 1);
      else if (argv[i + 1] !== undefined && !argv[i + 1].startsWith('--') && !BOOL.has(a.slice(2))) flags[a.slice(2)] = argv[++i];
      else flags[a.slice(2)] = true;
    } else rest.push(a);
  }
  return { flags, rest };
}
const BOOL = new Set(['json', 'strict', 'write', 'headed', 'help', 'quiet', 'scaffold', 'full', 'force', 'local', 'motion', 'absolute-hooks', 'kept', 'reverted', 'block']);
