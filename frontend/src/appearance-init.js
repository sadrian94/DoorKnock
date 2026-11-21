// Inlined before React so the initial appearance and the UI always come from the same build.
(() => {
  const key = 'doorknock_appearance';
  const defaults = { style: 'grove', mode: 'system' };
  const listeners = new Set();
  const media = window.matchMedia?.('(prefers-color-scheme: dark)');

  function normalize(value) {
    return {
      // Classic and unknown styles use Grove. Keep Calm's mode when switching between supported styles.
      style: value?.style === 'calm' ? 'calm' : defaults.style,
      mode: ['grove', 'calm'].includes(value?.style) && ['light', 'dark', 'system'].includes(value?.mode)
        ? value.mode : defaults.mode,
    };
  }

  function parse(value) {
    try { return normalize(JSON.parse(value)); }
    catch { return { ...defaults }; }
  }

  let preference;
  try { preference = parse(window.localStorage.getItem(key)); }
  catch { preference = { ...defaults }; }

  function apply() {
    const mode = preference.style === 'grove' ? 'dark'
      : preference.mode === 'system' ? (media?.matches ? 'dark' : 'light') : preference.mode;
    const root = document.documentElement;
    root.dataset.appearance = preference.style;
    root.dataset.colorMode = mode;
    root.style.colorScheme = mode;
  }

  function update(next) {
    const changed = next.style !== preference.style || next.mode !== preference.mode;
    if (changed) preference = Object.freeze(next);
    apply();
    if (changed) listeners.forEach(listener => listener());
  }

  preference = Object.freeze(preference);
  window.DoorKnockAppearance = {
    getSnapshot: () => preference,
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    setPreference(value) {
      update(normalize(value));
      try { window.localStorage.setItem(key, JSON.stringify(preference)); return true; }
      catch { return false; }
    },
  };

  media?.addEventListener('change', () => {
    if (preference.style === 'calm' && preference.mode === 'system') apply();
  });
  window.addEventListener('storage', event => {
    if (event.key === key || event.key === null) update(parse(event.newValue));
  });
  apply();
})();
