const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const path = require('node:path');

function event() {
  const listeners = new Set();
  return {
    addListener: fn => listeners.add(fn),
    hasListener: fn => listeners.has(fn),
    fire: (...args) => [...listeners].forEach(fn => fn(...args))
  };
}
for (const kind of ['chromium','firefox']) {
  const read = name => fs.readFileSync(path.join(__dirname,'..','browser',kind,name),'utf8');
  const actions = [], timers = new Map(), items = new Map();
  let port, fail = false, granted = false;
  const downloads = {
    onCreated:event(), onChanged:event(),
    pause(id, cb) {
      actions.push('pause');
      items.get(id).paused = true;
      if (kind === 'firefox') {
        Object.assign(items.get(id), {state:'interrupted',canResume:true});
        downloads.onChanged.fire({id,state:{current:'interrupted'},paused:{current:true}});
      }
      cb();
    },
    resume(id,cb) { actions.push('resume'); cb(); },
    cancel(id,cb) { actions.push('cancel'); cb(); },
    search({id}, cb) { cb([items.get(id)]); }
  };
  let stored = {};
  const chrome = {
    storage:{local:{get(key,cb){cb(stored);}}},
    action:{setBadgeText(){},setTitle(){}},
    permissions:{onAdded:event(),contains(_,cb){cb(granted);},remove(_,cb){granted=false;cb(true);}},
    contextMenus:{onClicked:event()},
    runtime:{id:'test',onInstalled:event(),onMessage:event(),connectNative() {
      if (fail) throw new Error('unavailable');
      port = {onMessage:event(),onDisconnect:event(),disconnect(){},postMessage(m){actions.push(m.action);port.payload=m;}};
      return port;
    }}
  };
  const context = {chrome,URL,TextEncoder,setTimeout(fn){timers.set(fn,fn);return fn;},clearTimeout(fn){timers.delete(fn);}};
  context.importScripts = name => vm.runInContext(read(name),context);
  vm.createContext(context);
  if (kind === 'firefox') context.importScripts('rules.js');
  vm.runInContext(read('background.js'),context);
  const offers=[];
  chrome.runtime.sendNativeMessage=(_,body,callback)=>{offers.push(body);callback({code:'queued'});};
  const id='VfDemo12345';
  const watch='https://www.youtube.com/watch?v='+id;
  const video=(height,url=watch,frameId=0,incognito=false)=>chrome.runtime.onMessage.fire(
      {action:'video',id,height},{id:'test',frameId,tab:{url,incognito}},()=>{});
  video(720,watch+'&list=private');
  video(0,'https://m.youtube.com/shorts/'+id);
  video('720');video(541);video(720,watch,1);video(720,watch,0,true);
  video(720,'https://www.youtube.com.evil.example/watch?v='+id);
  video(720,'https://www.youtube.com/watch?v=VfDemo54321');
  assert.deepEqual(JSON.parse(JSON.stringify(offers)),[
    {v:1,action:'offer',url:watch,height:720},{v:1,action:'offer',url:watch}]);
  offers.length=0;
  const lookup=(url,frameId=0,incognito=false)=>chrome.runtime.onMessage.fire(
      {action:'video_info',id,url:'ignored'},{id:'test',frameId,tab:{url,incognito}},()=>{});
  lookup(watch+'&list=private');
  lookup(watch,1);lookup(watch,0,true);lookup(watch.replace('www.youtube.com','example.com'));
  lookup(watch.replace(id,'VfDemo54321'));
  assert.deepEqual(JSON.parse(JSON.stringify(offers)),[{v:1,action:'video_info',id}]);
  const rules = vm.runInContext('captureRules',context);
  let seq = 0;
  function tick() {
    const fn = timers.keys().next().value;
    timers.delete(fn);
    fn();
  }
  function start(fields={}, wait=true) {
    const item = {id:++seq,url:'https://example.org/download?file=1',filename:'C:\\Folder\\test.zip',danger:'safe',
                  state:'in_progress',paused:false,bytesReceived:32768,...fields};
    items.set(item.id,item);
    downloads.onCreated.fire(item);
    if (wait && kind === "firefox" && timers.size) tick();
    return item;
  }
  start();
  assert.deepEqual(actions,[]);
  chrome.downloads=downloads;
  granted=true;
  chrome.permissions.onAdded.fire({permissions:['downloads']});
  for (const fields of [{incognito:true},{paused:true},{danger:'uncommon'},{state:'complete'},
    {url:'blob:https://example.org/id'},{url:'https://x:y@example.org/'},{byExtensionId:'other'}]) start(fields);
  assert.deepEqual(actions,[]);
  if (kind === 'firefox') {
    const early = start({bytesReceived:0});
    assert.deepEqual(actions, []);
    early.bytesReceived = 65536;
    tick();
    port.onMessage.fire({ok:false,code:'declined'});
    assert.deepEqual(actions.splice(0), ['pause','capture','resume']);
    const quick = start({},false);
    quick.state = 'complete';
    tick();
    const stopped = start({},false);
    downloads.onChanged.fire({id:stopped.id,paused:{current:true}});
    assert.equal(timers.size,0);
    start({bytesReceived:0});
    for(let i=0;i<14;i++) tick();
    assert.equal(timers.size,0);
    assert.deepEqual(actions, []);
  }
  const exclusions = rules.parse('*.Example.net, example.NET.', '.pdf; ZIP *.tar.gz');
  assert.deepEqual([...exclusions.hosts], ['example.net']);
  assert.deepEqual([...exclusions.types], ['pdf','zip','tar.gz']);
  for (const invalid of ['https://example.org/token','a..b','user@site.com','site:443'])
    assert.throws(() => rules.parse(invalid,''));
  assert.throws(() => rules.parse('','pdf?key'));
  stored = {captureExclusions:exclusions};
  for (const fields of [
    {url:'https://cdn.example.net/file'}, {referrer:'https://example.net/page'},
    {finalUrl:'https://example.net/a'}, {url:'https://example.org/file%2EPDF?x=1'},
    {filename:'C:/data/backup.TAR.GZ'}
  ]) start({filename:'doc.txt', ...fields});
  start();
  assert.deepEqual(actions, []);
  assert.equal(rules.excludes({url:'https://notexample.net/x?f=.pdf',filename:'a.pdf.txt'},exclusions),false);
  const late = start({filename:''});
  late.filename = 'late.pdf';
  tick();
  assert.deepEqual(actions,[]);
  start({url:'https://notexample.net/download',filename:'ok.txt'});
  assert.equal(port.payload.name, 'ok.txt');
  port.onMessage.fire({ok:false,code:'declined'});
  assert.deepEqual(actions.splice(0),['pause','capture','resume']);
  stored = {captureExclusions:{hosts:null}};
  start();
  assert.deepEqual(actions,[]);
  stored = {};
  const first = start();
  assert.deepEqual(actions,['pause','capture']);
  assert.equal(port.payload.name,'test.zip');
  assert.equal(Object.keys(port.payload).sort().join(','),'action,name,url,v');
  downloads.onCreated.fire(first);
  assert.equal(actions.length,2);
  let busy;
  chrome.runtime.onMessage.fire({action:'disableCapture'},{id:'test'},r => busy=r.busy);
  assert.ok(busy);
  port.onMessage.fire({ok:true,code:'accepted'});
  port.onDisconnect.fire();
  assert.deepEqual(actions.splice(0),['pause','capture','cancel']);
  for (const code of ['declined','disabled','busy','unavailable','queued','invalid_request']) {
    start();
    port.onMessage.fire({ok:false,code});
    assert.deepEqual(actions.splice(0),['pause','capture','resume']);
  }
  start();
  port.onDisconnect.fire();
  assert.deepEqual(actions.splice(0),['pause','capture','resume']);
  start();
  [...timers.values()][0]();
  assert.deepEqual(actions.splice(0),['pause','capture','resume']);
  const manual=start();
  downloads.onChanged.fire({id:manual.id,paused:{current:false}});
  port.onMessage.fire({ok:true,code:'accepted'});
  assert.deepEqual(actions.splice(0),['pause','capture']);
  const cancelled=start();
  Object.assign(cancelled,{state:'interrupted',paused:true,canResume:false,error:'USER_CANCELED'});
  downloads.onChanged.fire({id:cancelled.id,state:{current:'interrupted'}});
  assert.equal(timers.size,0);
  port.onMessage.fire({ok:true,code:'accepted'});
  assert.deepEqual(actions.splice(0),['pause','capture']);
  if (kind === 'chromium') {
    // The search snapshot can lag behind a cancellation notification.
    for (const delta of [{error:{current:'USER_CANCELED'}},{state:{current:'interrupted'}}]) {
      const stale = start();
      downloads.onChanged.fire({id:stale.id,...delta});
      assert.equal(timers.size,0);
      port.onMessage.fire({ok:true,code:'accepted'});
      assert.deepEqual(actions.splice(0),['pause','capture']);
    }
  }
  // A stale permission check must not pause a download after turning capture off.
  const {contains, remove} = chrome.permissions;
  let staleCheck, completeRemoval;
  chrome.permissions.contains = (_,cb) => { staleCheck = cb; };
  chrome.permissions.remove = (_,cb) => { completeRemoval = cb; };
  start();
  chrome.runtime.onMessage.fire({action:'disableCapture'},{id:'test'},()=>{});
  start({}, false);
  assert.equal(timers.size,0);
  completeRemoval(true);
  staleCheck(true);
  assert.deepEqual(actions,[]);
  chrome.permissions.contains = contains;
  chrome.permissions.remove = () => { throw new Error('Permission unavailable'); };
  let failedRemoval;
  chrome.runtime.onMessage.fire({action:'disableCapture'},{id:'test'},r=>failedRemoval=r);
  assert.equal(failedRemoval.removed,false);
  chrome.permissions.remove = remove;
  fail=true;
  start();
  assert.deepEqual(actions.splice(0),['pause','resume']);
  assert.equal(timers.size,0);
  chrome.runtime.onMessage.fire({action:'disableCapture'},{id:'test'},()=>{});
  start();
  assert.deepEqual(actions,[]);
  console.log(kind,'automatic handoff OK');
}

for (const kind of ['chromium','firefox']) {
  const nodes = {};
  const document = {getElementById(id) {
    return nodes[id] ??= {addEventListener(key, fn){this[key]=fn;}};
  }};
  const chrome = {
    tabs:{query(q, cb){cb([]);}},
    runtime:{sendMessage(msg,cb){cb({removed:true});}},
    permissions:{onAdded:event(),onRemoved:event(),contains(q,cb){cb(false);},request(q,cb){cb(true);}}
  };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,'..','browser',kind,'popup.js'),'utf8'),{document,chrome});
  const box = nodes.capture;
  assert.equal(box.checked,false);
  box.checked = true;
  box.change();
  assert.equal(box.checked,true);
  box.checked = false;
  box.change();
  assert.equal(box.checked,false);
  chrome.permissions.request = (q,cb) => cb(false);
  box.checked = true;
  box.change();
  assert.equal(box.checked,false);
  chrome.permissions.contains = (_,cb) => cb(true);
  chrome.permissions.onAdded.fire({permissions:['downloads']});
  assert.equal(box.checked,true);
  chrome.runtime.sendMessage = (_,cb) => cb({busy:true});
  box.checked = false;
  box.change();
  assert.equal(box.checked,true);
  assert.match(nodes['capture-state'].textContent,/đang chờ/);
  chrome.permissions.contains = (_,cb) => cb(false);
  chrome.permissions.onRemoved.fire({permissions:['downloads']});
  assert.equal(box.checked,false);
  console.log(kind,'capture switch OK');
}

// Exercise the content script without a network or a user profile. The full
// browser suite separately checks pointer placement and the native host.
for (const family of ['chromium','firefox']) {
  class Element {
    constructor(){
      this.children=[]; this.style={}; this.dataset={}; this.attrs={}; this.events={};
      this.offsetWidth=240; this.offsetHeight=40;this.classList={contains:()=>false};
    }
    attachShadow(){return this.shadow=new Element();}
    setAttribute(name,value){this.attrs[name]=value;}
    append(...nodes){for (const node of nodes) this.appendChild(node);}
    appendChild(node){this.children.push(node);if(typeof node==='object')node.parentNode=this;}
    replaceChildren(...nodes){this.children=[];this.append(...nodes);}
    addEventListener(key,fn){(this.events[key]??=[]).push(fn);}
    fire(key,attrs={}){
      for(const fn of this.events[key]||[])fn({isTrusted:true,target:this,currentTarget:this,
        stopPropagation(){},preventDefault(){},...attrs});
    }
    focus(){focused=this;}
    remove(){this.parentNode.children=this.parentNode.children.filter(n=>n!==this);this.parentNode=null;}
    set textContent(value){this.text=value;this.children=[];}
    get textContent(){return this.text;}
  }
  const document=new Element(),win=new Element(),messages=[],callbacks=[],saved=[];
  let focused,ad=false;
  const chrome={storage:{local:{get(k,fn){fn({videoHeight:720});},set(v,fn){saved.push(v.videoHeight);fn();}}},
    runtime:{sendMessage(m,fn){messages.push(m);callbacks.push(fn);}}};
  document.body=new Element();
  document.createElement=document.createElementNS=()=>new Element();
  document.querySelectorAll=()=>[];
  document.querySelector=selector=>ad&&selector.includes('.ad-showing')?new Element():null;
  win.top=win;
  const location={href:'https://www.youtube.com/watch?v=VfDemo12345'};
  const ctx={chrome,window:win,self:win,document,location,URL,innerWidth:360,innerHeight:640,
             MutationObserver:class {observe(){}disconnect(){}},queueMicrotask,
             setInterval(){},clearTimeout(){},setTimeout(){}};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,'..','browser',family,'video.js'),'utf8'),ctx);
  assert.equal(document.body.children.length,1);
  const host=document.body.children[0], [,bar,menu]=host.shadow.children;
  const [download,toggle]=bar.children, [,grid,saving,note,query]=menu.children;
  const go=url=>{location.href='https://www.youtube.com'+url;document.fire('yt-navigate-finish');};
  toggle.fire('click');
  assert.equal(focused,grid.children[4]);
  query.fire('click',{isTrusted:false});
  assert.equal(messages.length,0);
  query.fire('click');query.fire('click');
  assert.equal(messages.length,1);
  download.fire('click');
  assert.equal(messages.length,1,'do not send during a pending lookup');
  assert.equal(messages[0].action,'video_info');
  assert.equal(messages[0].id,'VfDemo12345');
  go('/shorts/VfDemo54321');
  callbacks.shift()({code:'formats',variants:[{height:360,size:500}]});
  assert.equal(grid.children[4].disabled,false);
  assert.equal(menu.hidden,true);
  toggle.fire('click');query.fire('click');
  callbacks.shift()({code:'sign_in'});
  assert.match(note.textContent,/xác minh/);
  download.fire('click');
  assert.equal(messages.length,2,'verification required');
  assert.equal(saving.hidden,true);
  const stop=menu.children[5];
  query.fire('click');
  assert.equal(stop.hidden,false);
  stop.fire('click',{isTrusted:false});
  assert.equal(query.disabled,true);
  stop.fire('click');
  assert.equal(stop.hidden,true);
  assert.match(note.textContent,/Đã dừng chờ/);
  callbacks.shift()({code:'formats',variants:[{height:720,size:52428800}]});
  assert.equal(download.attrs['aria-disabled'],'true');
  query.fire('click');
  callbacks.shift()({code:'network'});
  assert.match(note.textContent,/xác minh/);
  download.fire('click');
  assert.equal(messages.length,4,'network errors cannot undo a known restriction');
  query.fire('click');
  callbacks.shift()({code:'formats',variants:[{height:1080,size:52428800},{height:360,size:null}]});
  assert.equal(download.attrs['aria-disabled'],'false');
  assert.equal(grid.children[4].disabled,true);
  assert.equal(grid.children[3].children[0].textContent,'≈ 50 MiB');
  assert.equal(grid.children[6].children[0].textContent,'Chưa rõ');
  assert.equal(saved.length,0);
  download.fire('click');
  assert.equal(messages.length,5);
  assert.equal(saving.hidden,false);
  assert.equal(saving.children[0].disabled,true);
  saving.children[0].fire('click');
  saving.children[1].fire('click',{isTrusted:false});
  assert.equal(saved.length,0);
  saving.children[1].fire('click');
  assert.match(note.textContent,/1080p/);
  assert.equal(messages.length,5);
  grid.children[6].fire('click');
  assert.deepEqual(saved,[1080,360]);
  download.fire('click');
  assert.deepEqual({...messages[5]},{action:'video',height:360,id:'VfDemo54321'});
  go('/feed/subscriptions');
  assert.equal(document.body.children.length,0);
  ad=true;go('/watch?v=VfDemo12345');
  assert.equal(document.body.children.length,0);
  ad=false;go('/watch?v=VfDemo12345');
  assert.equal(document.body.children.length,1);
  console.log(family,'video fallback, trusted lookup, stale result, quality and handoff OK');
}
