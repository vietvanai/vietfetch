const fs = require('node:fs');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const path = require('node:path');
for (const kind of ['chromium','firefox']) {
  const read = name => fs.readFileSync(path.join(__dirname, '..','browser',kind,name),'utf8');
  assert.doesNotMatch(read('popup.css'), /<html|<!doctype/i);
  assert.match(read('popup.css'), /#connection[.]ready/);
  assert.match(read('popup.html'), /id="connection"/);
  const links = ['https://example.org/a.PDF#part','https://example.org/a.PDF','https://example.org/page',
    'https://a:b@example.org/secret.zip','blob:https://example.org/file.zip','https://example.org/get?x=1']
    .map(href => ({href, hasAttribute: key => key === 'download' && href.includes('get?')}));
  const urls = vm.runInNewContext(read('detect.js'),{document:{links},URL,TextEncoder});
  assert.deepEqual([...urls],['https://example.org/a.PDF','https://example.org/get?x=1']);
  const nodes = {}, sent = [];
  const document = {createElement: () => ({}), getElementById(id) {
    return nodes[id] ??= {addEventListener(key,fn){this[key]=fn},appendChild(){}};
  }};
  const chrome = {tabs:{query(q,cb){cb([{id:4}])},executeScript(id,args,cb){cb([urls])}},
    runtime:{sendNativeMessage(host,msg,cb){sent.push(msg);cb({code:'queued'})}},
    action:{setBadgeText(){}}};
  if(kind === 'chromium') chrome.scripting = {executeScript(args,cb){cb([{result:urls}])}};
  vm.runInNewContext(read('popup.js'),{document,chrome,URL,TextEncoder});
  nodes.detected.selectedOptions = [{value:'1'}];
  nodes.detected.change();
  assert.equal(nodes.url.value,urls[1]);
  assert.equal(sent.length,0);
  nodes.form.submit({preventDefault(){}});
  assert.equal(sent.length,1);
  assert.equal(sent[0].url,urls[1]);
  nodes.detected.selectedOptions = [{value:'0'}, {value:'1'}];
  nodes.detected.change();
  assert.equal(nodes.multi.hidden,false);
  assert.equal(sent.length,1);
  nodes.multi.click();
  assert.equal(sent[1].action,'offer_many');
  assert.deepEqual([...sent[1].urls],[...urls]);
  assert.equal(nodes.multi.hidden,true);
  assert.equal(nodes.connection.className,'ready');
  chrome.runtime.sendNativeMessage = (_, msg, cb) => cb({code:'disabled'});
  nodes.check.click();
  assert.equal(nodes.connection.className,'offline');
  console.log(kind,'OK');
}
for (const kind of ['chromium','firefox']) {
  const script=fs.readFileSync(path.join(__dirname,'..','browser',kind,'detect.js'),'utf8');
  const fixtures=['https://site.test/movie.mp4','https://site.test/voice.mp3','blob:https://site.test/1',
    'https://s.test/unsafe.m3u8','https://s.test/protected.mp4','https://s.test/a.mpd'];
  const document={links:[],querySelectorAll:()=>fixtures.map((currentSrc,i)=>({currentSrc,mediaKeys:i===4,querySelectorAll:()=>[]}))};
  assert.deepEqual([...vm.runInNewContext(script,{document,URL,TextEncoder})],fixtures.slice(0,2));
  const location=new URL('https://www.youtube.com/watch?v=VfDemo12345&list=private');
  assert.deepEqual([...vm.runInNewContext(script,{document,location,URL,TextEncoder})],['https://www.youtube.com/watch?v=VfDemo12345']);
}
