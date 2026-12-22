// Test helper: the page tests render on the server (renderToString), which reads the initial state of the language store, so a
// test chooses its language by mocking `useShellLang`. Usage: `vi.mock('@fasl-work/caos-app-shell', shellWithLang)` then `setTestLang('es')`.
let current: 'en' | 'es' = 'en';
export const setTestLang = (l: 'en' | 'es') => {
  current = l;
};
export async function shellWithLang(orig: () => Promise<Record<string, unknown>>) {
  const real = await orig();
  return { ...real, useShellLang: () => current };
}
