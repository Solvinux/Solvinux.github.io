/* Progressive enhancement: load one preview at a time, in manifest order.
   The static HTML indexes remain fully accessible with JS disabled. */
(() => {
  'use strict';
  const control = document.querySelector('[data-archive]');
  if (!control) return;
  const list = document.querySelector('[data-post-list]');
  const button = document.querySelector('[data-load-next]');
  const status = document.querySelector('[data-post-status]');
  const fallback = document.querySelector('[data-fallback-pagination]');
  if (!list || !button || !status || !fallback) return;
  const indexUrl = control.dataset.archive;
  let items, cursor = 0, busy = false;
  const text = (tag, value, cls) => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    el.textContent = value;
    return el;
  };
  async function next() {
    if (busy || !items || cursor >= items.length) return;
    busy = true;
    button.disabled = true;
    const p = items[cursor];
    try {
      const res = await fetch(p.preview, {credentials:'same-origin'});
      if (!res.ok) throw new Error('Preview unavailable');
      const data = await res.json();
      if (data.id !== p.id || data.url !== p.url) throw new Error('Preview mismatch');
      const card = document.createElement('article');
      card.className = 'post-card' + (data.image ? '' : ' no-image');
      if (data.image) {
        const img = document.createElement('img');
        img.src = data.image; img.alt = data.alt; img.loading = 'lazy'; img.decoding = 'async';
        card.append(img);
      }
      const copy = document.createElement('div'); copy.className='card-copy';
      const meta = document.createElement('div'); meta.className='post-meta';
      meta.append(text('span', data.category),text('span', data.date));
      const heading = text('h3','');
      const link = text('a', data.title); link.href=data.url; heading.append(link);
      const excerpt = text('p',data.summary);
      const more = text('a','Read article →','read'); more.href=data.url;
      copy.append(meta,heading,excerpt,more); card.append(copy); list.append(card);
      cursor++;
      status.textContent = cursor + ' of ' + items.length + ' articles shown.';
      button.hidden = cursor >= items.length;
    } catch {
      status.textContent = 'Unable to load the next article. Use the page links below or try again.';
      fallback.hidden = false;
    } finally {
      busy = false; button.disabled = false;
    }
  }
  async function init() {
    try {
      const res = await fetch(indexUrl,{credentials:'same-origin'});
      if (!res.ok) return;
      const manifest = await res.json();
      if (!Array.isArray(manifest.items) || !manifest.items.length) return;
      items = manifest.items;
      /* Keep the first server-rendered preview for fast loading and SEO. */
      if (!list.firstElementChild || list.firstElementChild.dataset.postId !== items[0].id) return;
      while (list.children.length > 1) list.lastElementChild.remove();
      cursor = 1;
      status.textContent = cursor + ' of ' + items.length + ' articles shown.';
      button.hidden = cursor >= items.length;
      button.addEventListener('click', next);
      fallback.hidden = false;
    } catch {/* static HTML is the robust fallback */}
  }
  init();
})();
