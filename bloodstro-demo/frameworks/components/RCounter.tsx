// A React counter with the markup of the demo's Counter island. The same file is the Astro twin's
// (astro-compare/frameworks-twin/src/components/RCounter.tsx); demo_frameworks checks that both copies are equal.
import { useState } from "react";

export default function RCounter({ start = 0 }: { start?: number }) {
  const [n, setN] = useState(start);
  return (
    <>
      <button type="button" data-bs="dec" aria-label="Decrement" onClick={() => setN(n - 1)}>-</button> <output data-bs="count">{n}</output> <button type="button" data-bs="inc" aria-label="Increment" onClick={() => setN(n + 1)}>+</button>
    </>
  );
}
