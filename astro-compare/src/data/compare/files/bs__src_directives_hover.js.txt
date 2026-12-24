// Custom client directive: `client:hover={{ delay: 50 }}` starts the island on the first pointer enter, after `delay` ms.
export default (start, opts, el) => {
  el.addEventListener("pointerenter", () => setTimeout(start, Number(opts.delay || 0)), { once: true })
}
