// Page elements
const list      = document.getElementById("list");
const player    = document.getElementById("player");
const info      = document.getElementById("info");
const menu      = document.getElementById("menu");
const menuLabel = document.getElementById("menu-label");
const logEl     = document.getElementById("log");

// The current hls.js player (null when nothing is playing)
let hls = null;

// Turn seconds into m:ss, e.g. 3600 -> "60:00"
function formatDuration(totalSeconds) {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = String(Math.round(totalSeconds % 60)).padStart(2, "0");
  return `${minutes}:${seconds}`;
}

// Add one line to the segment log and keep the newest line visible
function log(line) {
  logEl.textContent += line + "\n";           // textContent: never interpreted as HTML
  logEl.scrollTop = logEl.scrollHeight;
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
  logEl.textContent = "";                              // new video, new log

  if (Hls.isSupported()) {
    hls = new Hls();                                   // Chrome, Firefox, Edge: hls.js
    hls.loadSource(video.url);
    hls.attachMedia(player);

    // Every downloaded segment: size, download time and the Pod that served it
    // (from the X-Served-By header), so load balancing over replicas is visible.
    hls.on(Hls.Events.FRAG_LOADED, (event, data) => {
      const xhr = data.networkDetails;
      const servedBy = xhr && xhr.getResponseHeader ? xhr.getResponseHeader("X-Served-By") : "?";
      const kb = (data.frag.stats.loaded / 1024).toFixed(0);
      const ms = (data.frag.stats.loading.end - data.frag.stats.loading.start).toFixed(0);
      log(`segment #${data.frag.sn}  ${kb} KB  ${ms} ms  served by: ${servedBy}`);
    });

    hls.on(Hls.Events.ERROR, (event, data) => {
      if (data.fatal) info.textContent = "Playback error: " + data.details;
    });
  } else if (player.canPlayType("application/vnd.apple.mpegurl")) {
    player.src = video.url;                            // Safari / iPhone: built-in HLS
    log("Native HLS playback: no per-segment log in this browser.");
  } else {
    info.textContent = "This browser can't play HLS video.";
    return;
  }
  player.play().catch(() => {});                      // autoplay may be blocked; controls still work

}

loadVideos();