// A finished answer is read from its beginning. Streamlit would keep pulling the chat to its end, so its pull has no effect until the next question.
{ const main = document.querySelector('[data-testid="stAppScrollToBottomContainer"]'), own = Object.getOwnPropertyDescriptor(Element.prototype, "scrollTop");
let mine = true; const stop = () => { mine = false };
if (main) Object.defineProperty(main, "scrollTop", {configurable: true, get() { return own.get.call(main) }, set() {}});
["wheel", "touchstart", "keydown", "mousedown"].forEach(kind => window.addEventListener(kind, stop, {once: true, passive: true, capture: true}));
const go = () => { const all = document.querySelectorAll(".begin"); if (mine) all[all.length - 1]?.scrollIntoView({block: "start"}) };
[100, 400, 900].forEach(wait => setTimeout(go, wait)) }
