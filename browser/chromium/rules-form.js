(() => {
  const form = document.getElementById('rules');
  const domains = form.elements.domains;
  const extensions = form.elements.extensions;
  const status = document.getElementById('rules-status');
  const count = document.getElementById('rules-count');
  const fields = form.querySelector('fieldset');
  function display(rules) {
    domains.value = rules.hosts.join(', ');
    extensions.value = rules.types.join(', ');
    count.textContent = String(rules.hosts.length + rules.types.length);
    fields.disabled = false;
  }
  captureRules.read(rules => {
    if (rules) display(rules);
    else status.textContent = 'Không đọc được danh sách. Hãy mở lại tiện ích.';
  });
  form.addEventListener('input', () => { status.textContent = 'Chưa lưu thay đổi.'; });
  form.addEventListener('submit', event => {
    event.preventDefault();
    let rules;
    try { rules = captureRules.parse(domains.value, extensions.value); }
    catch (error) { status.textContent = error.message; return; }
    fields.disabled = true;
    chrome.storage.local.set({[captureRules.key]:rules}, () => {
      fields.disabled = false;
      if (chrome.runtime.lastError) {
        status.textContent = 'Không thể lưu. Hãy thử lại.';
        return;
      }
      display(rules);
      status.textContent = 'Đã lưu cho các lượt tải mới.';
    });
  });
})();
