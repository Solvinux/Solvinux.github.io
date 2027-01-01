"use strict";
document.querySelectorAll(".article-video .video-frame[data-youtube-id]").forEach((frame) => {
  const id = frame.dataset.youtubeId;
  const button = frame.querySelector(".video-load");
  if (!/^[A-Za-z0-9_-]{11}$/.test(id) || !button) return;
  button.hidden = false;
  button.addEventListener("click", () => {
    const player = document.createElement("iframe");
    player.src = "https://www.youtube-nocookie.com/embed/" + id + "?autoplay=1&playsinline=1";
    player.title = frame.dataset.videoTitle || "Related YouTube video";
    player.referrerPolicy = "strict-origin-when-cross-origin";
    player.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
    player.allowFullscreen = true;
    frame.classList.add("video-active");
    frame.replaceChildren(player);
    player.focus();
  }, { once: true });
});
