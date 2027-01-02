// Code that Reanimated runs on the phone's UI thread may only call functions marked 'worklet'. Anything else closes the
// iPhone and Android app at once, while the web (where it is all one thread) shows nothing wrong.
import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import { test } from 'node:test';

const babel = createRequire(import.meta.url)('@babel/core');
const ROOT = path.resolve(import.meta.dirname, '..');
const SRC = path.join(ROOT, 'src');

const marked = (source, name) => {
  const at = source.search(new RegExp(`(function|const|let)\\s+${name}\\b`));
  return at >= 0 && /^[^;]*?\{\s*'worklet'/.test(source.slice(at));
};

/** Functions called on the UI thread that aren't worklets; `readModule` gives the source an import points to. */
function wrongCalls(source, filename, readModule) {
  const { code } = babel.transformSync(source, {
    filename, cwd: ROOT, babelrc: false, configFile: false,
    parserOpts: { plugins: ['typescript', 'jsx'] },
    plugins: ['react-native-worklets/plugin'],
  });
  const from = new Map();
  for (const [, names, module] of source.matchAll(/import\s+(?:[\w$]+\s*,\s*)?\{([^}]*)\}\s*from\s*['"]([^'"]+)['"]/g))
    for (const n of names.split(',')) {
      const [name, as] = n.trim().replace(/^type\s+/, '').split(/\s+as\s+/);
      if (name) from.set(as ?? name, { name, module });
    }
  const wrong = [];
  let worklets = 0;
  for (const [, text] of code.matchAll(/code:\s*("(?:[^"\\]|\\.)*")/g)) {
    worklets++;
    const body = JSON.parse(text);
    const closure = body.match(/const\s*[[{]([^\]}]*)[\]}]\s*=\s*this\.__closure/)?.[1].split(',').map((n) => n.trim()) ?? [];
    for (const name of closure) {
      if (!name || !new RegExp(`(?<![\\w$.])${name.replaceAll('$', '\\$')}\\(`).test(body)) continue;
      const origin = from.get(name);
      const ours = !origin || /^[@.]\.?\//.test(origin.module);
      if (ours && !marked(origin ? readModule(origin.module) : source, origin?.name ?? name)) wrong.push(name);
    }
  }
  return { wrong, worklets };
}

const reader = (file) => (module) => {
  const base = module.startsWith('@/') ? path.join(SRC, module.slice(2)) : path.resolve(path.dirname(file), module);
  const found = ['', '.tsx', '.ts', '.native.ts', '.native.tsx'].map((e) => base + e).find((p) => path.extname(p) && existsSync(p));
  assert.ok(found, `${module}, imported in ${file}, was not found`);
  return readFileSync(found, 'utf8');
};

test('the check sees a plain function called in an animated style', () => {
  const source = `import { useAnimatedStyle } from 'react-native-reanimated';
    import { plain, fine } from '@/lib/x';
    export function A({ on }) { return useAnimatedStyle(() => ({ color: plain(on.value), left: fine(1) })); }`;
  const module = "export const plain = (n) => n;\nexport function fine(n: number) {\n  'worklet';\n  return n;\n}";
  assert.deepEqual(wrongCalls(source, path.join(SRC, 'components/ui.tsx'), () => module).wrong, ['plain']);
});

test('the UI thread only calls worklets', () => {
  let worklets = 0;
  const wrong = readdirSync(SRC, { recursive: true })
    .filter((f) => /\.tsx?$/.test(f))
    .map((f) => path.join(SRC, f))
    .flatMap((file) => {
      const source = readFileSync(file, 'utf8');
      if (!/react-native-(reanimated|worklets|gesture-handler)/.test(source)) return [];
      const found = wrongCalls(source, file, reader(file));
      worklets += found.worklets;
      return found.wrong.map((name) => `${path.relative(ROOT, file)}: ${name}()`);
    });
  assert.ok(worklets > 10, `only ${worklets} worklets found`);
  assert.deepEqual(wrong, []);
});
