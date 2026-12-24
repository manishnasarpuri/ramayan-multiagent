// Plays a recording as soon as the ones before it are finished. It belongs to the window, so it goes on when the page is drawn again.
(() => {
  const line = window.readAloud = window.readAloud || { waiting: [], playing: null };
  line.next = () => {
    const sound = line.waiting.shift();
    line.playing = sound ? new Audio(sound) : null;
    if (!line.playing) return;
    line.playing.onended = line.playing.onerror = line.next;
    line.playing.play().catch(line.next);
  };
  line.waiting.push("data:audio/mp4;base64,SOUND");
  if (!line.playing) line.next();
})();
