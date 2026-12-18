/*
  present.js: Present mode for a stage, for teaching from the front of a room.

  addPresentMode(section, { play, prev, next }) puts a Present button next to
  the stage's Next button. Present shows the stage full screen and stops it
  playing by itself; from then on each press steps it once, like a build in
  a slide deck. A presentation clicker is a keyboard, so the keys it sends
  are the ones handled here:

    Next      Page Down, Right or Down arrow, Space, N
    Back      Page Up, Left or Up arrow, P
    Blank     B or full stop (black), W or comma (white); any key brings it back
    Leave     Esc, or the Exit button

  The keys are taken only while this stage is presenting, so Page Down still
  scrolls the page the rest of the time. The buttons it is given are the
  stage's own, so Present works with any player that has Play, Back and Next.
  Calling it again for the same section does nothing, so a player that is
  rebuilt (a new flow, a new lens) keeps the one button.
*/

const NEXT = new Set(["PageDown", "ArrowRight", "ArrowDown", " ", "Spacebar", "n", "N"]);
const PREV = new Set(["PageUp", "ArrowLeft", "ArrowUp", "p", "P"]);
const BLACK = new Set(["b", "B", "."]);
const WHITE = new Set(["w", "W", ","]);

const fullscreenElement = () => document.fullscreenElement || document.webkitFullscreenElement || null;

/** Is this stage being presented? Players check it before playing by themselves. */
export const isPresenting = (section) => section.classList.contains("is-presenting");

export function addPresentMode(section, { play, prev, next }) {
  if (section.dataset.present === "on") return;
  section.dataset.present = "on";

  const button = document.createElement("button");
  button.type = "button";
  button.className = "button present-toggle";
  button.textContent = "Present";
  button.setAttribute("aria-pressed", "false");
  button.title = "Full screen; a clicker or the arrow keys step through";
  next.after(button);

  const hint = document.createElement("p");
  hint.className = "present-hint";
  hint.textContent = "Clicker, Page Down or → for next · Page Up or ← for back · B to blank · Esc to leave";
  next.closest(".stage-controls")?.append(hint);

  const blank = document.createElement("div");
  blank.className = "present-blank";
  blank.hidden = true;
  section.append(blank);

  let wentFullscreen = false;
  let scrollWas = 0;

  function enter() {
    scrollWas = window.scrollY;
    if (play.getAttribute("aria-pressed") === "true") play.click(); // stop, and stay stopped
    section.classList.add("is-presenting");
    document.documentElement.classList.add("is-presenting-stage");
    button.textContent = "Exit";
    button.setAttribute("aria-pressed", "true");
    if (!section.hasAttribute("tabindex")) section.tabIndex = -1;
    section.focus({ preventScroll: true });
    const request = section.requestFullscreen || section.webkitRequestFullscreen;
    if (request) {
      try {
        const result = request.call(section);
        wentFullscreen = true;
        result?.catch?.(() => { wentFullscreen = false; }); // refused: the page-filling layout still works
      } catch { wentFullscreen = false; }
    }
  }

  function leave() {
    if (!isPresenting(section)) return;
    section.classList.remove("is-presenting");
    document.documentElement.classList.remove("is-presenting-stage");
    blank.hidden = true;
    button.textContent = "Present";
    button.setAttribute("aria-pressed", "false");
    if (fullscreenElement() === section) (document.exitFullscreen || document.webkitExitFullscreen).call(document)?.catch?.(() => {});
    wentFullscreen = false;
    button.focus({ preventScroll: true });
    window.scrollTo(0, scrollWas); // back where the reader was, whatever full screen did to the page
  }

  button.addEventListener("click", () => (isPresenting(section) ? leave() : enter()));

  const onFullscreenChange = () => {
    // The browser's own Esc leaves full screen; leave Present mode with it.
    if (wentFullscreen && fullscreenElement() !== section) leave();
  };
  document.addEventListener("fullscreenchange", onFullscreenChange);
  document.addEventListener("webkitfullscreenchange", onFullscreenChange);

  // Capture, so the keys reach this before the page scrolls or a focused button acts.
  document.addEventListener("keydown", (event) => {
    if (!isPresenting(section) || event.altKey || event.ctrlKey || event.metaKey) return;
    const { key } = event;
    const take = () => { event.preventDefault(); event.stopPropagation(); };
    if (!blank.hidden) {
      // Any key brings the stage back; Esc also leaves.
      take();
      blank.hidden = true;
      if (key === "Escape") leave();
      return;
    }
    if (key === "Escape") { take(); leave(); return; }
    if (key === "F5") { take(); return; } // some clickers send it; reloading would lose the place
    if (BLACK.has(key) || WHITE.has(key)) {
      take();
      blank.classList.toggle("is-white", WHITE.has(key));
      blank.hidden = false;
      return;
    }
    if (NEXT.has(key)) { take(); if (!next.disabled) next.click(); return; }
    if (PREV.has(key)) { take(); if (!prev.disabled) prev.click(); }
  }, true);
}
