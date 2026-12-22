// The live news video at the top of every workspace page.
// TO CHANGE THE VIDEO: replace the link below. Leave it empty ("") to hide the player.
const VIDEO = "https://www.youtube.com/watch?v=u3OqNyEeqdY";

const box = document.getElementById("liveVideo");
const intro = document.getElementById("intro");
const root = document.documentElement;
const YOUTUBE = "https://www.youtube-nocookie.com";
let player;

// Accepts watch, live, share (youtu.be) and embed links. Anything else gives no player.
function videoId(link) {
  try {
    const url = new URL(link);
    const host = url.hostname.replace(/^(www|m)\./, "");
    const id = host === "youtu.be" ? url.pathname.slice(1)
      : host === "youtube.com" ? url.searchParams.get("v") || url.pathname.match(/^\/(?:live|embed)\/([^/]+)/)?.[1] : "";
    return /^[\w-]{11}$/.test(id || "") ? id : "";
  } catch { return ""; }
}

const id = videoId(VIDEO);

function mount() {
  // Wait until the intro and the galaxy have closed, so the video never competes with them.
  if (intro.open || root.classList.contains("galaxy-open")) return;
  watcher.disconnect();
  if (box.firstChild) return; // One player only: replaying the intro must not add another.
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  player = document.createElement("iframe");
  player.title = "Live market news video";
  player.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
  player.allowFullscreen = true;
  player.referrerPolicy = "strict-origin-when-cross-origin"; // YouTube refuses players that hide the site's address.
  // Browsers only allow automatic playback without sound. Visitors can unmute in the player.
  player.src = `${YOUTUBE}/embed/${id}?autoplay=${still ? 0 : 1}&mute=1&playsinline=1&rel=0&enablejsapi=1`;
  player.addEventListener("load", askSize);
  box.append(player);
}

// Phone previews in desktop browsers give players from other sites the wrong size, so the picture would fill only part
// of its frame. YouTube reports the size it was given; the frame is corrected by the difference. On real screens the
// two sizes match and nothing changes.
let asking = 0;
function askSize() {
  // On a slow connection the player may not be ready to answer yet, so keep asking for up to 20 seconds.
  let tries = 40;
  clearInterval(asking);
  asking = setInterval(() => {
    player.contentWindow?.postMessage(JSON.stringify({ event: "listening", id: 1 }), YOUTUBE);
    if (!--tries) clearInterval(asking);
  }, 500);
}

addEventListener("message", e => {
  if (!player || e.source !== player.contentWindow || e.origin !== YOUTUBE) return;
  let message;
  try { message = JSON.parse(e.data); } catch { return; }
  if (message?.event !== "initialDelivery") return;
  clearInterval(asking);
  const measured = player.clientWidth / message.info?.size?.width;
  if (!(measured > .2 && measured < 6) || Math.abs(measured - 1) < .03) return;
  ratio = measured;
  fit();
});

let ratio = 1;
function fit() {
  // The reported size is a whole number, so go slightly over rather than leave a thin gap.
  player.style.width = player.style.height = ratio === 1 ? "" : ratio * 100.4 + "%";
  // Chrome paints at most 1.3 screen widths of a player from another site, so keep the frame inside that.
  box.style.maxWidth = ratio > 1 ? innerWidth * 1.28 / ratio + "px" : "";
}

// Measure again when a phone preview is switched on or off. Zooming keeps the window's size in real
// pixels the same, so it never restarts the video.
const inPixels = () => [innerWidth * devicePixelRatio, innerHeight * devicePixelRatio];
let density = devicePixelRatio, pixels = inPixels(), resizing = 0;
addEventListener("resize", () => {
  clearTimeout(resizing);
  resizing = setTimeout(() => {
    const now = inPixels();
    const switched = density !== devicePixelRatio && now.some((n, i) => Math.abs(n / pixels[i] - 1) > .05);
    density = devicePixelRatio;
    pixels = now;
    if (!player) return;
    if (!switched) return fit();
    player.remove();
    ratio = 1;
    box.style.maxWidth = "";
    watchPage(); // If the galaxy is open right now, the player returns when it closes.
    mount();
  }, 300);
});

const watcher = new MutationObserver(mount);
const watchPage = () => watcher.observe(root, { attributes: true, attributeFilter: ["class"] });
if (id) {
  box.hidden = false;
  watchPage();
  // galaxy.js loads first, so by the time this runs after the intro the galaxy is already open.
  intro.addEventListener("close", mount);
  addEventListener("load", () => setTimeout(mount, 400));
}
