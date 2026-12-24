// Stops reading aloud at once and forgets what was waiting.
(() => {
  const line = window.readAloud;
  if (!line) return;
  line.waiting = [];
  if (!line.playing) return;
  line.playing.onended = line.playing.onerror = null;
  line.playing.pause();
  line.playing = null;
})();
