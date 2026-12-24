// Blood splatter for the script page: a TypeScript module bundled into the page script at build time.
export interface Splat { x: number; y: number; r: number }

/** `n` deterministic drops from `seed` (a small LCG, so both builds draw the same picture for the same click). */
export function splats(seed: number, n: number): Splat[] {
  let s = (seed * 2654435761) >>> 0;
  const next = (): number => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
  const out: Splat[] = [];
  for (let i = 0; i < n; i++) out.push({ x: next() * 100, y: next() * 100, r: 4 + next() * 22 });
  return out;
}

export function paint(host: HTMLElement, list: Splat[]): number {
  for (const d of list) {
    const e = document.createElement('span');
    e.className = 'drop';
    e.style.left = `${d.x.toFixed(2)}%`;
    e.style.top = `${d.y.toFixed(2)}%`;
    e.style.width = e.style.height = `${d.r.toFixed(1)}px`;
    host.appendChild(e);
  }
  return host.querySelectorAll('.drop').length;
}
