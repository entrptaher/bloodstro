// client:hover={{ delay }}: hydrate on the first pointer enter, after `delay` ms (same as the demo's src/directives/hover.js)
export default (load, opts, el) => {
  el.addEventListener('pointerenter', () => setTimeout(async () => { const hydrate = await load(); await hydrate(); }, Number(opts.value?.delay || 0)), { once: true });
};
