/* global Hls */
// Page elements
const list = document.getElementById("list");
const player = document.getElementById("player");
const info = document.getElementById("info");
const quality = document.getElementById("quality");
const menu = document.getElementById("menu");
const menuLabel = document.getElementById("menu-label");
const qualitySelect = document.getElementById("quality-select");

// When the user changes the quality, tell hls.js to switch to that level
qualitySelect.onchange = () => {
  if (hls) hls.nextLevel = Number(qualitySelect.value);
};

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
    const response = await fetch("/videos");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const videos = await response.json();

    menuLabel.textContent = `Videos (${videos.length})`;

    if (videos.length === 0) {
      list.textContent = "No videos yet. Run scripts/encode_hls.py to add one.";
      return;
    }

    list.textContent = "";
    for (const video of videos) {
      const button = document.createElement("button");
      button.innerHTML = `<span class="video-name"></span><span class="video-length">${formatDuration(video.duration)}</span>`;
      button.querySelector(".video-name").textContent = video.source; // set safely as text
      button.onclick = () => play(video, button);
      list.appendChild(button);
    }
  } catch (err) {
    console.error(err);
    list.textContent = "Couldn't load the video list. Check that the server is running.";
  }
}

// Start playback, ignoring the browser's autoplay refusal
function startPlayback() {
  player.play().catch(() => { });
}

// Play one video's HLS playlist
function play(video, button) {
  menu.open = false;
  menuLabel.textContent = `Now playing: ${video.source}`;

  document.querySelectorAll("#list button").forEach(b => b.classList.remove("active"));
  button.classList.add("active");

  const names = video.renditions.map(r => r.name).join(", ");
  info.textContent = `Available qualities: ${names}`;
  quality.textContent = "";

  if (hls) { hls.destroy(); hls = null; } // stop the previous video

  if (Hls.isSupported()) {
    // Most browsers: hls.js, which gives us quality events
    hls = new Hls();

    // When the manifest is parsed, populate the quality selector and start playback
    hls.on(Hls.Events.MANIFEST_PARSED, () => {
      qualitySelect.innerHTML = '<option value="-1">Auto</option>';
      hls.levels.forEach((level, index) => {
        const option = document.createElement("option");
        option.value = index;
        option.textContent = `${level.height}p`;
        qualitySelect.appendChild(option);
      });
      qualitySelect.disabled = false;
      startPlayback();
    });

    hls.on(Hls.Events.LEVEL_SWITCHED, (_event, data) => {
      const level = hls.levels[data.level];
      quality.textContent = `Now streaming: ${level.height}p`;
    });

    hls.on(Hls.Events.ERROR, (_event, data) => {
      console.error("hls.js error", data);
      if (data.fatal) {
        info.textContent = "Playback failed. See the browser console for details.";
      }
    });

    hls.loadSource(video.url);
    hls.attachMedia(player);
  } else if (player.canPlayType("application/vnd.apple.mpegurl")) {
    // Safari / iPhone: built-in HLS (no quality events)
    player.src = video.url;
    quality.textContent = "Quality: automatic (native player)";
    startPlayback();
  } else {
    info.textContent = "This browser can't play HLS video.";
  }
}

loadVideos();
