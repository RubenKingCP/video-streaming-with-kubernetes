// Page elements
const list      = document.getElementById("list");
const player    = document.getElementById("player");
const info      = document.getElementById("info");
const menu      = document.getElementById("menu");
const menuLabel = document.getElementById("menu-label");

// The current hls.js player (null when nothing is playing)
let hls = null;

// Turn seconds into m:ss, e.g. 3600 -> "60:00"
function formatDuration(totalSeconds) {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = String(Math.round(totalSeconds % 60)).padStart(2, "0");
  return `${minutes}:${seconds}`;
}

// Get the videos from the API and make a button for each
async function loadVideos() {
  try {
    const response = await fetch("/api/videos");
    const videos = await response.json();

    menuLabel.textContent = `Videos (${videos.length})`;

    if (videos.length === 0) {
      list.textContent = "No videos yet. Run scripts/make-hls.py to add one.";
      return;
    }

    list.textContent = "";
    for (const video of videos) {
      const button = document.createElement("button");
      button.innerHTML = `<span class="video-name"></span><span class="video-length">${formatDuration(video.duration)}</span>`;
      button.querySelector(".video-name").textContent = video.source;   // set safely as text
      button.onclick = () => play(video, button);
      list.appendChild(button);
    }
  } catch (err) {
    list.textContent = "Couldn't load the video list. Check that the server is running.";
  }
}

// Play one video's HLS playlist
function play(video, button) {
  menu.open = false;                                   // close the list
  menuLabel.textContent = `Now playing: ${video.source}`;

  document.querySelectorAll("#list button").forEach(b => b.classList.remove("active"));
  button.classList.add("active");
  info.textContent = `${video.segments.length} segments of ${video.segment_seconds} seconds`;

  if (hls) { hls.destroy(); hls = null; }              // stop the previous video

  if (player.canPlayType("application/vnd.apple.mpegurl")) {
    player.src = video.url;                            // Safari / iPhone: built-in HLS
  } else if (Hls.isSupported()) {
    hls = new Hls();                                   // other browsers: hls.js
    hls.loadSource(video.url);
    hls.attachMedia(player);
  } else {
    info.textContent = "This browser can't play HLS video.";
    return;
  }
  player.play();

}

loadVideos();