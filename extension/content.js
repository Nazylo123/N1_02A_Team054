(async () => {
  if (window.__team054CvatMounted) return;
  window.__team054CvatMounted = true;
  try {
    const url = chrome.runtime.getURL('panel.mjs');
    const mod = await import(url);
    mod.mountTeam054Panel();
  } catch (err) {
    console.error('[Team054 Extension] Không thể khởi tạo bảng điều khiển:', err);
  }
})();
