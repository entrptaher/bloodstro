// Loads the liquid layer (design/blood) once the page is idle, so the WebGL2 bundle never competes with first paint.
// canvas.blood-canvas and button.blood-toggle are named on purpose: the build keeps a CSS rule only when its words turn up in a script the page names.
(window.requestIdleCallback || ((f) => setTimeout(f, 400)))(() => import('/blood.js'), { timeout: 1500 });
