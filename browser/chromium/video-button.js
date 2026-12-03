(() => {
  const host = document.createElement('div');
  const shadow = host.attachShadow({mode: 'open'});
  const style = document.createElement('style');
  style.textContent = `
    :host { all: initial; position: fixed; z-index: 2147483647; }
    :host([hidden]) { display: none !important; }
    button { background: #087b72; color: #fff; border: 1px solid #fff8;
      border-radius: 6px; padding: 8px 12px; cursor: pointer;
      font: 600 13px system-ui, sans-serif; box-shadow: 0 2px 8px #0005; }
    button:focus-visible { outline: 2px solid white; outline-offset: 2px; }
    button:disabled { cursor: wait; }
    [role="status"]:not(:empty) { display: block; max-width: 220px; margin-top: 4px;
      padding: 5px 8px; border-radius: 4px; background: #17292c; color: white;
      font: 13px system-ui, sans-serif; }
  `;
  const button = document.createElement('button');
  const status = document.createElement('span');
  button.type = 'button';
  button.textContent = 'Tải với VietFetch';
  status.setAttribute('role', 'status');
  shadow.append(style, button, status);
  host.hidden = true;
  document.documentElement.append(host);

  let activeVideo;
  let activeUrl;
  let pendingFrame;
  let statusTimeout;

  function videoUrl(video) {
    const page = new URL(location.href);
    if (['www.youtube.com', 'youtube.com', 'm.youtube.com'].includes(page.hostname)) {
      const id = page.pathname === '/watch'
        ? page.searchParams.get('v')
        : /^\/(?:shorts|live)\/([\w-]+)\/?$/.exec(page.pathname)?.[1];
      return /^[\w-]{11}$/.test(id || '') ? `https://www.youtube.com/watch?v=${id}` : '';
    }
    try {
      const url = new URL(video.currentSrc || video.src);
      return ['https:', 'http:'].includes(url.protocol) && !url.username && !url.password ? url.href : '';
    } catch {
      return '';
    }
  }

  function positionButton() {
    pendingFrame = undefined;
    let candidate;
    if (!document.fullscreenElement) {
      for (const video of document.querySelectorAll('video')) {
        const rect = video.getBoundingClientRect();
        const left = Math.max(0, rect.left);
        const top = Math.max(0, rect.top);
        const width = Math.min(innerWidth, rect.right) - left;
        const height = Math.min(innerHeight, rect.bottom) - top;
        if (width < 180 || height < 100 || width * height <= (candidate?.area ?? 0)) continue;
        if (getComputedStyle(video).visibility !== 'visible') continue;
        const url = videoUrl(video);
        if (url) candidate = {video, url, left, top, area: width * height};
      }
    }
    if (candidate?.url !== activeUrl) status.textContent = '';
    activeVideo = candidate?.video;
    activeUrl = candidate?.url;
    host.hidden = !candidate;
    if (candidate) {
      host.style.left = `${candidate.left + 8}px`;
      host.style.top = `${candidate.top + 8}px`;
    }
  }

  function schedulePosition() {
    pendingFrame ??= requestAnimationFrame(positionButton);
  }

  function includesVideo(node) {
    return node.nodeType === Node.ELEMENT_NODE && (node.matches('video') || node.querySelector('video'));
  }

  const videos = new ResizeObserver(schedulePosition);
  function observeVideos() {
    videos.disconnect();
    document.querySelectorAll('video').forEach(video => videos.observe(video));
    schedulePosition();
  }

  new MutationObserver(mutations => {
    if (mutations.some(({addedNodes, removedNodes}) =>
      [...addedNodes, ...removedNodes].some(includesVideo))) observeVideos();
  }).observe(document.documentElement, {childList: true, subtree: true});
  window.addEventListener('scroll', schedulePosition, {capture: true, passive: true});
  window.addEventListener('resize', schedulePosition);
  window.addEventListener('popstate', schedulePosition);
  document.addEventListener('yt-navigate-finish', schedulePosition);
  document.addEventListener('loadedmetadata', schedulePosition, true);
  document.addEventListener('loadstart', schedulePosition, true);
  document.addEventListener('emptied', schedulePosition, true);
  document.addEventListener('fullscreenchange', schedulePosition);

  button.addEventListener('click', async event => {
    if (!event.isTrusted || !activeVideo?.isConnected) return;
    const url = videoUrl(activeVideo);
    if (!url) return;
    clearTimeout(statusTimeout);
    button.disabled = true;
    status.textContent = 'Đang kết nối…';
    let code;
    try {
      ({code} = await chrome.runtime.sendMessage({action: 'offer-video', url}));
    } catch {
      code = 'unavailable';
    } finally {
      button.disabled = false;
    }
    status.textContent = code === 'queued'
      ? 'Xác nhận trong VietFetch.'
      : code === 'busy'
        ? 'Xử lý liên kết đang chờ trong VietFetch rồi thử lại.'
        : 'Mở VietFetch, bật tiếp nhận và kiểm tra kết nối tiện ích.';
    statusTimeout = setTimeout(() => { status.textContent = ''; }, 5000);
  });
  observeVideos();
})();
