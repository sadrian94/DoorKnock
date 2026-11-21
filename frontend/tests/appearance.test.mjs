import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
import { createServer } from 'vite';

const source = readFileSync(new URL('../src/appearance-init.js', import.meta.url), 'utf8');
const key = 'doorknock_appearance';

test('the current HTML initializes appearance synchronously without a cached script URL', async () => {
  const index = readFileSync(new URL('../index.html', import.meta.url), 'utf8');
  const vite = await createServer({ server: { middlewareMode: true, ws: false } });
  try {
    const html = await vite.transformIndexHtml('/', index);
    const bootstrap = html.indexOf(`<script>${source}</script>`);
    assert.ok(bootstrap >= 0 && bootstrap < html.indexOf('src="/src/main.tsx"'));
    assert.doesNotMatch(html, /src="[^"]*appearance-init\.js/);
  } finally {
    await vite.close();
  }
});

function browser(saved, { dark = false, blocked = false } = {}) {
  const storage = new Map(saved === undefined ? [] : [[key, saved]]);
  const events = new Map();
  const media = { matches: dark, addEventListener: (_, listener) => { media.listener = listener; } };
  const document = { documentElement: { dataset: {}, style: {} } };
  const window = {
    localStorage: {
      getItem(name) { if (blocked) throw new Error('Storage disabled'); return storage.get(name) ?? null; },
      setItem(name, value) { if (blocked) throw new Error('Storage disabled'); storage.set(name, value); },
    },
    matchMedia: () => media,
    addEventListener: (type, listener) => events.set(type, listener),
  };
  vm.runInNewContext(source, { window, document });
  const api = window.DoorKnockAppearance;
  assert.ok(api, 'Appearance should initialize before the React application loads');
  return { api, document, storage, media, events };
}

test('fresh, damaged and legacy Classic preferences fall back to dark Grove', () => {
  for (const saved of [undefined, '{broken', 'null', '[]', '{"style":"unknown","mode":"light"}', '{"style":"classic","mode":"system"}']) {
    for (const dark of [false, true]) {
      const { api, document, storage } = browser(saved, { dark });
      assert.equal(api.getSnapshot().mode, 'system');
      assert.equal(document.documentElement.dataset.appearance, 'grove');
      assert.equal(document.documentElement.dataset.colorMode, 'dark');
      assert.equal(document.documentElement.style.colorScheme, 'dark');
      assert.equal(storage.get(key), saved, 'Reading preferences must not rewrite storage');
    }
  }
});

test('Calm honors explicit modes and follows system changes only in System mode', () => {
  const { api, document, media, storage } = browser('{"style":"calm","mode":"system"}');
  assert.equal(document.documentElement.dataset.colorMode, 'light');
  media.matches = true; media.listener();
  assert.equal(document.documentElement.dataset.colorMode, 'dark');
  api.setPreference({ style: 'calm', mode: 'light' });
  media.listener();
  assert.equal(document.documentElement.dataset.colorMode, 'light');
  assert.equal(document.documentElement.style.colorScheme, 'light');
  assert.equal(JSON.parse(storage.get(key)).mode, 'light');
  api.setPreference({ style: 'grove', mode: 'system' });
  media.matches = false; media.listener();
  assert.equal(document.documentElement.dataset.colorMode, 'dark');
});

test('an explicitly saved Calm mode survives switching to Grove and reloading', () => {
  const { api, storage, document } = browser('{"style":"calm","mode":"light"}', { dark: true });
  assert.equal(document.documentElement.dataset.colorMode, 'light');
  api.setPreference({ ...api.getSnapshot(), style: 'grove' });
  const reload = browser(storage.get(key), { dark: true });
  assert.equal(reload.document.documentElement.dataset.appearance, 'grove');
  assert.equal(reload.document.documentElement.dataset.colorMode, 'dark');
  reload.api.setPreference({ ...reload.api.getSnapshot(), style: 'calm' });
  assert.equal(reload.document.documentElement.dataset.colorMode, 'light');
});

test('storage denial still allows appearance changes for the current session', () => {
  const { api, document } = browser(undefined, { blocked: true });
  assert.equal(api.setPreference({ style: 'calm', mode: 'dark' }), false);
  assert.equal(document.documentElement.dataset.appearance, 'calm');
  assert.equal(document.documentElement.dataset.colorMode, 'dark');
  assert.equal(api.getSnapshot().style, 'calm');
});

test('cross-tab changes notify subscribers and unsubscribe stops notifications', () => {
  const { api, document, events } = browser();
  let changes = 0;
  const unsubscribe = api.subscribe(() => { changes += 1; });
  events.get('storage')({ key, newValue: '{"style":"calm","mode":"dark"}' });
  assert.equal(api.getSnapshot().style, 'calm');
  assert.equal(document.documentElement.dataset.colorMode, 'dark');
  assert.equal(changes, 1);
  unsubscribe();
  events.get('storage')({ key, newValue: null });
  assert.equal(document.documentElement.dataset.appearance, 'grove');
  assert.equal(changes, 1);
});

test('preference snapshots are stable and duplicate selections do not notify', () => {
  const { api } = browser();
  assert.equal(api.getSnapshot(), api.getSnapshot());
  let changes = 0;
  api.subscribe(() => { changes += 1; });
  api.setPreference({ style: 'calm', mode: 'light' });
  api.setPreference({ style: 'calm', mode: 'light' });
  assert.equal(changes, 1);
});

test('both styles keep navigation counts and filled actions readable', () => {
  const css = readFileSync(new URL('../src/appearance.css', import.meta.url), 'utf8');
  const luminance = rgb => rgb.map(value => value / 255)
    .map(value => value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4)
    .reduce((sum, value, index) => sum + value * [0.2126, 0.7152, 0.0722][index], 0);
  const contrast = (a, b) => (Math.max(luminance(a), luminance(b)) + 0.05)
    / (Math.min(luminance(a), luminance(b)) + 0.05);
  const blocks = [...css.matchAll(/^(html\[data-appearance="(?:calm|grove)"\]\[data-color-mode="(?:light|dark)"\](?:,\s*html\[data-appearance="grove"\]\[data-color-mode="dark"\])?) \{([\s\S]*?)^\}/gm)];
  const palettes = {};
  for (const [, selectors, block] of blocks) {
    const roles = Object.fromEntries([...block.matchAll(/--ui-([\w-]+): ([\d ]+);/g)]
      .map(([, name, value]) => [name, value.trim().split(' ').map(Number)]));
    for (const [, style, mode] of selectors.matchAll(/data-appearance="(\w+)"\]\[data-color-mode="(\w+)"/g)) {
      const key = `${style} ${mode}`;
      palettes[key] = { ...palettes[key], ...roles };
    }
  }
  assert.deepEqual(Object.keys(palettes).sort(), ['calm dark', 'calm light', 'grove dark']);
  for (const [mode, palette] of Object.entries(palettes)) {
    const badgeBackground = palette['fill-amber-800'].map((value, index) => value * 0.8 + palette['fill-amber-600'][index] * 0.2);
    assert.ok(contrast(palette['ink-amber-100'], badgeBackground) >= 4.5, `${mode}: selected navigation count`);
    for (const tone of ['amber', 'emerald', 'blue', 'red']) {
      for (const shade of ['500', '600']) {
        assert.ok(contrast(palette[tone === 'amber' ? 'on-action' : 'on-color'], palette[`fill-${tone}-${shade}`]) >= 4.5,
          `${mode}: ${tone} ${shade} action text`);
      }
    }
  }
  const grove = palettes['grove dark'];
  assert.deepEqual(grove.page, [17, 19, 17]);
  assert.deepEqual(grove['fill-amber-500'], [239, 196, 123]);
  for (const surface of ['page', 'panel', 'raised', 'hover']) {
    for (const ink of ['heading', 'body-text', 'muted', 'subtle', 'ink-emerald-400', 'ink-amber-400']) {
      assert.ok(contrast(grove[ink], grove[surface]) >= 4.5, `Grove: ${ink} on ${surface}`);
    }
  }
  const mix = (foreground, background, alpha) => foreground.map((value, index) => value * alpha + background[index] * (1 - alpha));
  assert.deepEqual(grove.panel, [26, 29, 25]);
  assert.deepEqual(grove['ink-emerald-400'], [182, 215, 161]);
  assert.deepEqual(grove['chart-weekly-bar'], [100, 123, 94]);
  for (const surface of [grove.panel, mix(grove.raised, grove.panel, 0.5)]) {
    assert.ok(contrast(grove['chart-weekly-bar'], surface) >= 3, 'Grove: unselected weekly bar');
  }
  assert.ok(contrast(grove['ink-emerald-400'], grove['chart-track']) >= 3, 'Grove: conversion bar');
});
