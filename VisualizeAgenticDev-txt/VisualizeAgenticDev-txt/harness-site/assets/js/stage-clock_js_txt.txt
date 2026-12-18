/*
  stage-clock.js: the clock every stage runs on.

  A stage draws itself as a pure function of one number, t. The clock owns
  that number: `shown` chases `target` at a pace you can watch, frame by
  frame, and stops when it gets there. Nothing runs while the stage is off
  screen.

  createClock(container, { end, render, onFrame, onArrive }):
  - render(t)   draw the scene at time t
  - onFrame(t)  called after every draw
  - onArrive(t) called when the shown time reaches the target
*/

import { prefersReducedMotion } from "./scene.js";

export function createClock(container, { end, render, onFrame = () => {}, onArrive = () => {} }) {
  let shown = 0;
  let target = 0;
  let visible = false;
  let frame = 0;
  let last = 0;
  let motion = !prefersReducedMotion();
  let pace = 0; // units per second while playing; 0 means "catch up"

  const clamp = (t) => Math.min(end, Math.max(0, t));

  function tick(now) {
    frame = 0;
    const dt = Math.min(0.05, Math.max(0, (now - last) / 1000));
    last = now;
    const gap = target - shown;
    if (Math.abs(gap) < 0.0005) { shown = target; render(shown); onFrame(shown); onArrive(shown); return; }
    // Forward at a pace you can watch; faster only when far behind. Back is quick.
    const speed = gap > 0 ? (pace || Math.max(0.7, gap * 1.0)) : Math.max(2.5, -gap * 4);
    shown += Math.sign(gap) * Math.min(Math.abs(gap), speed * dt);
    render(shown);
    onFrame(shown);
    if (visible) frame = requestAnimationFrame(tick);
  }

  function wake() {
    if (frame || !visible) return;
    last = performance.now();
    frame = requestAnimationFrame(tick);
  }

  /** Move towards t. `rate` fixes the forward speed (units per second). */
  function setTarget(t, { rate = 0 } = {}) {
    target = clamp(t);
    pace = rate;
    if (!motion) { shown = target; render(shown); onFrame(shown); return; }
    if (Math.abs(target - shown) < 0.0005) { onArrive(shown); return; }
    wake();
  }

  /** Jump to t with no movement. */
  function snapTo(t) {
    target = shown = clamp(t);
    render(shown);
    onFrame(shown);
  }

  let observer = null;
  if ("IntersectionObserver" in window) {
    observer = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; if (visible) wake(); }, { threshold: 0.25 });
    observer.observe(container);
  } else {
    visible = true;
  }

  return {
    setTarget,
    snapTo,
    allowMotion(on) { motion = on; },
    /** Draw again at the current time, after the scene was rebuilt. */
    refresh() { render(shown); },
    /** Stop for good, before the scene is replaced by another. */
    dispose() { cancelAnimationFrame(frame); frame = 0; visible = false; observer?.disconnect(); },
    end,
    get t() { return shown; },
    get moving() { return Math.abs(target - shown) > 0.001; },
  };
}
