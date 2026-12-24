// The demo's Counter island as a Preact component: same markup (buttons and output), same behavior.
import { useState } from 'preact/hooks';
export default function PCounter({ start = 0 }) {
  const [n, setN] = useState(start);
  return (
    <>
      <button type="button" data-bs="dec" aria-label="Decrement" onClick={() => setN(n - 1)}>-</button> <output data-bs="count">{n}</output> <button type="button" data-bs="inc" aria-label="Increment" onClick={() => setN(n + 1)}>+</button>
    </>
  );
}
