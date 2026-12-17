import { useCallback, useEffect, useRef, useState } from 'react';

// null means no successful response yet; an empty collection is real data.
export function useCollection<T>(url: string, parse: (body: unknown) => T) {
  const [state, setState] = useState<{ data: T | null; status: 'loading' | 'ready' | 'error' }>({ data: null, status: 'loading' });
  const active = useRef<AbortController | null>(null);
  const refresh = useCallback(async () => {
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    setState(previous => ({ ...previous, status: 'loading' }));
    try {
      const response = await fetch(url, { signal: controller.signal });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = parse(await response.json());
      if (!controller.signal.aborted) setState({ data, status: 'ready' });
    } catch {
      if (!controller.signal.aborted) setState(previous => ({ ...previous, status: 'error' }));
    }
  }, [url, parse]);
  useEffect(() => {
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    async function load() {
      try {
        const response = await fetch(url, { signal: controller.signal });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = parse(await response.json());
        if (!controller.signal.aborted) setState({ data, status: 'ready' });
      } catch {
        if (!controller.signal.aborted) setState(previous => ({ ...previous, status: 'error' }));
      }
    }
    void load();
    return () => controller.abort();
  }, [url, parse]);
  return { ...state, refresh };
}
