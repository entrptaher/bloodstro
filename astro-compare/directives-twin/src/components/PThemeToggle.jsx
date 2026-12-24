// The demo's ThemeToggle island as a Preact component: same button, toggles data-theme on <html> and stores it.
export default function PThemeToggle() {
  const flip = () => {
    // no data-theme means the default Blood theme, which is dark
    const next = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light';
    document.documentElement.dataset.theme = next;
    localStorage.setItem('theme', next);
  };
  return <button type="button" aria-label="Toggle theme" data-bs="btn" onClick={flip}>Theme</button>;
}
