/*
  stage-player.js: play controls for a stage with one caption per event.

  The stage plays by itself when most of it is on screen and stops when it
  leaves. Pause, Back, Next, the arrow keys and the scrub bar hand control
  to the reader. With reduced motion nothing plays; a note offers to turn
  motion on. A Present button (present.js) shows the stage full screen and
  steps it once per clicker press; while presenting it never plays by itself.

  runStagePlayer({
    section,                 the .stage element
    els: { caption, status, play, prev, next, seek, motionNote },
    mount: (callbacks) => stage   builds the stage (see stage-clock.js)
    caption: (k) => string, status: (k) => string,
    rate: (k) => events per second while event k plays,
    watch,                   optional: the element whose visibility starts and stops play
                             (default: section)
    startAt,                 optional: the event to open on (default: the first)
  })

  The stage it returns also has jumpTo(k): stop, cut to the start of event k
  and play that one event; and destroy(): stop and let go of the controls, so
  a new player can take them over.
*/

import { addPresentMode, isPresenting } from "./present.js";

const EPS = 0.001;

export function runStagePlayer({ section, els, mount, caption, status, rate = () => 0.5, watch = section, startAt = 0 }) {
  const controller = new AbortController();
  const { signal } = controller;
  const { play, prev, next, seek, motionNote } = els;
  let playing = false;
  let userPaused = false; // the reader took control; do not auto-resume
  let dwell = 0;
  let seeking = false;
  let current = -1;

  let motionOn = false;
  const reduced = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches && !motionOn;

  function show(k) {
    if (k === current) return;
    current = k;
    els.status.textContent = status(k);
    els.caption.textContent = caption(k);
    els.caption.classList.remove("is-fresh");
    void els.caption.offsetWidth; // restart the fade for the new text
    els.caption.classList.add("is-fresh");
  }

  const stage = mount({
    onFrame: (t) => {
      if (!seeking) seek.value = String(t);
      prev.disabled = t <= 1 + EPS;
      next.disabled = t >= stage.end - EPS;
    },
    onArrive: () => {
      if (!playing) return;
      // Hold long enough to read the caption, then move on; loop at the end.
      const atEnd = stage.t >= stage.end - EPS;
      const words = caption(current).split(/\s+/).length;
      window.clearTimeout(dwell);
      dwell = window.setTimeout(() => {
        if (!playing) return;
        if (atEnd) stage.snapTo(0);
        head();
      }, atEnd ? 4500 : Math.max(700, words * 110));
    },
  });
  const last = stage.end - 1;
  seek.max = String(stage.end);
  const eventAt = (t) => Math.min(last, Math.max(0, Math.ceil(t - EPS) - 1));

  /** Play the event that time t is in, or the next one if it has finished. */
  function head() {
    const k = Math.min(last, Math.floor(stage.t + EPS));
    show(k);
    stage.setTarget(k + 1, { rate: rate(k) });
  }

  function setPlaying(on) {
    playing = on;
    window.clearTimeout(dwell);
    play.textContent = on ? "Pause" : "Play";
    play.setAttribute("aria-pressed", String(on));
    if (!on) { stage.setTarget(stage.t); return; }
    if (stage.t >= stage.end - EPS) stage.snapTo(0);
    head();
  }

  /** Stop playing and rest on event k. */
  function goEvent(k) {
    userPaused = true;
    if (playing) setPlaying(false);
    show(k);
    stage.setTarget(k + 1);
  }

  play.addEventListener("click", () => {
    if (reduced()) { if (!next.disabled) next.click(); return; }
    userPaused = playing;
    setPlaying(!playing);
  }, { signal });
  // Next finishes the event in progress, or plays the following one.
  next.addEventListener("click", () => goEvent(Math.min(last, Math.floor(stage.t + EPS))), { signal });
  prev.addEventListener("click", () => goEvent(Math.max(0, Math.ceil(stage.t - EPS) - 2)), { signal });

  section.addEventListener("keydown", (event) => {
    if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || event.target === seek) return;
    if (event.key === "ArrowRight" && !next.disabled) { event.preventDefault(); next.click(); }
    if (event.key === "ArrowLeft" && !prev.disabled) { event.preventDefault(); prev.click(); }
  }, { signal });

  seek.addEventListener("input", () => {
    seeking = true;
    userPaused = true;
    if (playing) setPlaying(false);
    const t = Number(seek.value);
    stage.snapTo(t);
    show(eventAt(t));
  }, { signal });
  seek.addEventListener("change", () => { seeking = false; }, { signal });

  const syncMotion = () => {
    motionNote.hidden = !reduced();
    stage.allowMotion(!reduced());
  };
  motionNote.querySelector("button").addEventListener("click", () => {
    motionOn = true;
    syncMotion();
    userPaused = false;
    setPlaying(true);
  }, { signal });

  addPresentMode(section, { play, prev, next });

  const first = Math.min(last, Math.max(0, startAt));
  stage.snapTo(reduced() ? first + 1 : first);
  show(first);
  syncMotion();

  const observers = [];
  if ("IntersectionObserver" in window) {
    observers[0] = new IntersectionObserver(([entry]) => {
      const inView = entry.intersectionRatio >= 0.55;
      if (inView && !playing && !userPaused && !reduced() && !isPresenting(section)) setPlaying(true);
      if (!inView && playing) setPlaying(false);
    }, { threshold: [0, 0.55, 1] });
    observers[0].observe(watch);
  }

  // The stage fills the screen under the site header, whatever height that wraps to.
  const header = document.querySelector(".site-header");
  const setHeader = () => document.documentElement.style.setProperty("--header-h", `${header.offsetHeight}px`);
  setHeader();
  if ("ResizeObserver" in window) {
    observers[1] = new ResizeObserver(setHeader);
    observers[1].observe(header);
  }

  /** Stop, cut to the start of event k, and play that one event. */
  function jumpTo(k) {
    userPaused = true;
    if (playing) setPlaying(false);
    stage.snapTo(k);
    if (reduced()) stage.snapTo(k + 1);
    show(k);
    stage.setTarget(k + 1);
  }

  /** Stop and release the buttons, keys and observers. */
  function destroy() {
    playing = false;
    window.clearTimeout(dwell);
    controller.abort();
    observers.forEach((observer) => observer?.disconnect());
    stage.dispose?.();
  }

  return Object.assign(stage, { jumpTo, destroy });
}
