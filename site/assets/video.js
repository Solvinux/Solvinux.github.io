"use strict";
document.querySelectorAll(".article-video .video-frame[data-youtube-id]").forEach((frame) => {
  const id = frame.dataset.youtubeId;
  const button = frame.querySelector(".video-load");
  if (!/^[A-Za-z0-9_-]{11}$/.test(id) || !button) return;
  button.hidden = false;
  button.addEventListener("click", () => {
    const player = document.createElement("iframe");
    player.src = "https://www.youtube-nocookie.com/embed/" + id;
    player.title = frame.dataset.videoTitle || "Related YouTube video";
    player.referrerPolicy = "strict-origin-when-cross-origin";
    player.allow = "encrypted-media; picture-in-picture; fullscreen";
    player.allowFullscreen = true;
    frame.classList.add("video-active");
    frame.replaceChildren(player);
    player.focus();
  }, { once: true });
});
