// Shared by the popup and background script. Never persist download metadata.
const captureRules = (() => {
  const key = 'captureExclusions';
  function parse(domains, extensions) {
    function list(input, normalize) {
      const values = [...new Set(input.split(/[\s,;]+/).filter(Boolean).map(normalize))];
      if (values.length > 100) throw Error('Mỗi nhóm được nhập tối đa 100 mục.');
      return values;
    }
    const hosts = list(domains, raw => {
      const invalid = Error('Chỉ nhập tên miền, ví dụ example.org. Không nhập đường dẫn hay cổng.');
      const name = raw.toLowerCase().replace(/^\*\./, '').replace(/\.$/, '');
      if (!name || /[^\p{L}\p{M}\p{N}.-]/u.test(name)) throw invalid;
      let host;
      try { host = new URL('https://' + name).hostname; } catch { throw invalid; }
      if (host.length > 253 || host.split('.').some(p => !p || p.length > 63 || /^-|-$/.test(p))) throw invalid;
      return host;
    });
    const types = list(extensions, raw => {
      const ext = raw.toLowerCase().replace(/^\*?\./, '');
      if (ext.length > 40 || !/^[a-z0-9]+(?:[._-][a-z0-9]+)*$/.test(ext))
        throw Error('Đuôi tệp không hợp lệ. Ví dụ pdf, zip, tar.gz.');
      return ext;
    });
    return {hosts, types};
  }
  function read(done) {
    chrome.storage.local.get(key, data => {
      if (chrome.runtime.lastError) return done(null);
      let rules;
      try {
        const value = data[key];
        rules = value === undefined ? parse('', '') : parse(value.hosts.join(' '), value.types.join(' '));
      } catch { return done(null); }
      done(rules);
    });
  }
  function excludes(item, rules) {
    const names = [(item.filename || '').split(/[\\/]/).pop()];
    for (const value of [item.url, item.finalUrl, item.referrer]) {
      if (!value) continue;
      let url;
      try { url = new URL(value); } catch { continue; }
      const host = url.hostname.replace(/\.$/, '');
      if (rules.hosts.some(h => host === h || host.endsWith('.' + h))) return true;
      if (value === item.referrer && value !== item.url && value !== item.finalUrl) continue;
      const file = url.pathname.split('/').pop();
      try { names.push(decodeURIComponent(file)); } catch { names.push(file); }
    }
    return names.some(file => rules.types.some(ext => file.toLowerCase().endsWith('.' + ext)));
  }
  return {key, parse, read, excludes};
})();
