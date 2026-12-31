// Run with node lab/bar_startup_test.cjs. No browser, device, network or wall clock.
const { test } = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs'), vm = require('node:vm'), path = require('node:path')
const page = fs.readFileSync(process.argv[2] || path.join(__dirname, '../src/ui/capsule.html'), 'utf8')
const script = page.split('<script>')[1].split('</script>')[0]
const noop = () => {}
const drain = () => new Promise(resolve => setImmediate(resolve))
function pending() {
  let resolve, reject
  const promise = new Promise((yes, no) => { resolve = yes; reject = no })
  return { promise, resolve, reject }
}
function stream() {
  const track = { stops: 0, stop() { this.stops++ } }
  return { track, getTracks: () => [track], getAudioTracks: () => [track] }
}
function element() {
  const handlers = {}
  return {
    dataset: {}, children: [], childNodes: [], firstChild: { setAttribute: noop },
    lastChild: { replaceChildren(...nodes) { this.childNodes = nodes } }, lastElementChild: {}, value: '', textContent: '', offsetWidth: 60,
    style: { setProperty: noop }, classList: { toggle: noop, add: noop, remove: noop, contains: () => false },
    cloneNode() { const e = element(); e.children = this.children.map(() => element()); return e },
    getContext: () => ({ measureText: text => ({ width: 6 * text.length }) }),
    setAttribute(k,v) { if(k==='role') this.role=v }, append: noop, remove: noop, focus: noop, querySelector: x => x === 'kbd' ? {textContent:'Alt'} : null,
    appendChild(child) { this.childNodes.push(child); return child },
    replaceChildren() { this.childNodes = [] },
    addEventListener(event, fn) { handlers[event] = fn },
    requestSubmit() { this.onsubmit({ preventDefault: noop }) },
    click() {
      assert.ok(!this.hidden && !this.disabled, this.textContent + ' unavailable')
      let stopped = false
      const e = { detail: 1, pointerId: 12, stopImmediatePropagation() { stopped = true } }
      this.onpointerdown?.(e)
      handlers.click?.(e)
      if (!stopped) this.onclick(e)
    }
  }
}
function bar(voice = 'chatgpt', firstOffer) {
  const controls = {}, events = {}, sent = [], mics = [], peers = [], timers = []
  const $ = id => controls[id] ||= element()
  let clock = 10000
  class Peer {
    constructor() { peers.push(this); this.iceGatheringState = 'complete' }
    addTrack() {}
    createDataChannel() { return this.dc = {} }
    async createOffer() { return peers.length === 1 && firstOffer ? firstOffer.promise : { sdp: 'fake' } }
    async setLocalDescription(offer) { this.localDescription = offer }
    setRemoteDescription() { this.answer = pending(); return this.answer.promise }
    close() { this.closed = true }
  }
  const context = vm.createContext({
    window: { shell: {} }, document: {
      getElementById: $, body: element(), documentElement: element(), createElement: element,
      querySelectorAll: () => [], hasFocus: () => false
    },
    navigator: { mediaDevices: {
      addEventListener: noop, enumerateDevices: async () => [{ kind: 'audioinput' }],
      getUserMedia() { const mic = pending(); mics.push(mic); return mic.promise }
    } },
    performance: { now: () => clock }, location: { search: '?preview' }, URLSearchParams,
    matchMedia: () => ({ matches: true }), ResizeObserver: class { observe() {} },
    setTimeout: fn => timers.push(fn), setInterval: noop, clearTimeout: noop, clearInterval: noop,
    localStorage: {}, RTCPeerConnection: Peer, addEventListener: (name, fn) => { events[name] = fn },
    wire: { readyState: 1, send(data) { if (typeof data === 'string') sent.push(JSON.parse(data)) } }
  })
  const run = text => vm.runInContext(text, context)
  // Keep paint, call, hang, the message dispatcher, form and click handlers intact.
  run(script.replace("stir();say('Waking up'", `
    ws=wire; globalThis.captureAbove=above; more=grow=above=far=fit=weigh=steps=roomy=none;
    listen=cue=blip=none;
    globalThis.captureMeter=meter; meter=()=>({close:none}); globalThis.captureTap=tap; tap=()=>({close:none});
    sound=async()=>{ctx??={createMediaStreamDestination:()=>({stream:{getTracks:()=>[]}}),close:none}}; sound()
    stir();say('Waking up'`))
  const push = message => context.window.preview(message)
  if (voice !== null) push({t: 'ready', voice})
  function key(code) {
    events.keydown({target: $('box'), code, key: code, preventDefault: noop})
    events.keyup({code})
  }
  return { $, run, mics, peers, push, key, events, timers, enter: () => key('Enter'), later: ms => clock += ms, sent: type => sent.filter(m => !type || m.t === type) }
}
test('opening Practice never mistakes the submitted command for a draft of the first lesson', () => {
  const { $, run, push, enter, sent } = bar()
  push({t:'write'})
  $('box').value = 'let me practise'
  run('drafts()') // a tick while he types; the lesson can open before the next one
  enter()
  let drafting = false
  const requests = []
  for (const m of sent()) {
    if (m.t === 'drafting') drafting = m.on
    if (m.t === 'type') requests.push([m.text, drafting])
  }
  assert.deepEqual(requests, [['let me practise', false]])
})
test('the program hears that a draft grows, and never which words', () => {
  const { $, run, push, later, sent } = bar()
  push({t:'write'})
  for (const text of ['m', 'my s', 'my secret', 'my secret', 'my secret']) { $('box').value = text; run('drafts()'); later(1100) }
  assert.deepEqual(sent('drafting'), Array(3).fill({t:'drafting', on:true}))
  assert.ok(!JSON.stringify(sent()).includes('my'))
  $('box').value = ''; run('drafts()')
  assert.deepEqual(sent('drafting').at(-1), {t:'drafting', on:false})
})
test('Practice does not pair a made-up outcome with the last real request', () => {
  const { $, run, push } = bar()
  $('told').children = [element(), element()]
  run('above=captureAbove')
  const notice = () => $('told').children.map(c => c.textContent)
  push({t:'job', text:'What is nineteen times nine?'})
  push({t:'result', status:'answer', text:'171', ms:10})
  push({t:'mode', to:'practice'})
  push({t:'write', on:true})
  assert.deepEqual(notice(), ['', 'Practice'])
  push({t:'result', practice:true, status:'done', text:'Done: Wrote “Hello there”', ms:1})
  assert.deepEqual(notice(), ['', 'Practice'])
  push({t:'mode', to:''})
  assert.deepEqual(notice(), ['What is nineteen times nine?', '171'])
})
function warming() {
  const b = bar(null)
  b.$('told').children = [element(), element()]
  b.run('above=captureAbove')
  b.push({t:'warming'})
  b.push({t:'write'})
  const input = text => { b.$('box').value = text; b.$('box').oninput() }
  input('Hey Hermes, check the build.')
  b.enter()
  return {...b, input, notice: () => b.$('told').children.map(c => c.textContent).join(' ')}
}
test('Enter during startup keeps the draft visible and submits it exactly once', () => {
  const { $, push, enter, later, sent, notice } = warming()
  enter()
  push({t:'warming', local:true})
  assert.equal($('box').value, 'Hey Hermes, check the build.')
  assert.equal($('type').hidden, false)
  assert.match(notice(), /as soon as I am ready/)
  assert.equal($('main').textContent, 'Stop')
  assert.deepEqual(sent('type'), [])
  later(29999)
  push({t:'ready',voice:'none'})
  push({t:'ready',voice:'none'})
  assert.deepEqual(sent('type'), [{t:'type',text:'Hey Hermes, check the build.'}])
  assert.equal($('box').value, '')
  assert.equal($('type').hidden, true)
})
test('edits stop automatic sending until the replacement is submitted', () => {
  const { input, enter, sent, push, notice } = warming()
  input('Hey OMP, check the tests')
  assert.doesNotMatch(notice(), /as soon as I am ready/)
  push({t:'ready'})
  assert.deepEqual(sent('type'), [])
  enter()
  assert.deepEqual(sent('type'), [{t:'type',text:'Hey OMP, check the tests'}])
})
test('what he writes while a question is open goes to the job and never answers it', () => {
  const b = bar('none')
  b.run('wire.readyState=1')
  const press = (key, target = 'ask', more = {}) => { b.events.keydown({ target: b.$(target), code: key, key, preventDefault: noop, ...more }); b.events.keyup({ code: key }) }
  b.push({ t: 'job', text: 'Make names.csv and total.txt' })
  b.push({ t: 'hold', what: 'Save it as names.csv in Press', of: 7 })
  b.run('aim(true)')
  b.later(5000)
  press('n')
  assert.equal(b.$('type').hidden, false)
  assert.deepEqual(b.sent('answer'), [])
  b.$('box').value = 'yes, no, put Bo into names.csv'
  b.$('box').oninput()
  press('Enter', 'box')
  assert.deepEqual(b.sent('type'), [{ t: 'type', text: 'yes, no, put Bo into names.csv' }])
  assert.deepEqual(b.sent('answer'), [])
  press('Enter')
  assert.deepEqual(b.sent('answer'), [])
  b.run('byKey()')
  press('y', 'ask', { altKey: true })
  assert.deepEqual(b.sent('answer'), [{ t: 'answer', yes: true, of: 7 }])
})
test('after such words the box is closed, so the next question gets its keys as ever', () => {
  const b = bar('none')
  b.push({ t: 'job', text: 'Make names.csv and total.txt' })
  b.run('write(true)')
  b.push({ t: 'hold', what: 'Save it as names.csv in Press', of: 7 })
  b.run('aim(true)')
  b.$('box').value = 'put Bo into names.csv'
  b.events.keydown({ target: b.$('ask'), code: 'Enter', key: 'Enter', preventDefault: noop })
  b.events.keyup({ code: 'Enter' })
  assert.deepEqual(b.sent('type'), [{ t: 'type', text: 'put Bo into names.csv' }])
  b.push({ t: 'held', yes: true })
  assert.equal(b.$('type').hidden, true)
  b.push({ t: 'hold', what: 'Save it as total.txt in Press', of: 8 })
  b.run('byKey()')
  assert.equal(b.run('keys'), true)
})
test('a question that comes up in the middle of a word keeps the word', async () => {
  const b = bar('none')
  b.push({ t: 'job', text: 'Make names.csv' })
  b.run('write(true)')
  b.$('box').value = 'put B'
  b.$('box').oninput()
  b.run('document.hasFocus=()=>true;gone=false')
  let at = ''
  for (const id of ['box', 'ask']) b.$(id).focus = () => { at = id }
  b.push({ t: 'hold', what: 'Save it as names.csv in Press', of: 7 })
  assert.deepEqual([at, b.$('type').hidden], ['box', false])      // he writes on in the same box, and no letter goes to the card
  await drain()
  b.timers.forEach(f => typeof f === 'function' && String(f).includes('noting') && f())
  assert.equal(at, 'box')
  assert.equal(b.$('box').value, 'put B')
  b.push({ t: 'held', yes: false })
  assert.equal(b.$('box').value, 'put B')
  assert.equal(b.$('type').hidden, false)
  assert.deepEqual(b.sent('answer'), [])
})
test('only the replacement still waiting on Enter is sent', () => {
  const { input, enter, push, sent } = warming()
  input('Hey OMP, review this')
  enter()
  push({t:'ready'})
  assert.deepEqual(sent('type'), [{t:'type',text:'Hey OMP, review this'}])
})
for (const [name, cancel, draft='Hey Hermes, check the build.'] of [
  ['Escape', b => b.key('Escape')],
  ['Stop button', b => b.$('main').click()],
  ['a typed stop', b => { b.input('Stop.'); b.enter() }, 'Stop.'],
  ['closing the box', b => b.$('write').click()],
  ['a disconnected socket', b => b.run('wire.readyState=3')],
  ['an intervening approval card', b => {
    b.push({t:'hold',what:'Allow access',of:'q'})
    b.push({t:'held',yes:false})
  }],
  ['Stop from the session', b => b.push({t:'stopping'})],
  ['lock', b => b.push({t:'ready',shut:true})],
  ['elapsed deadline even after repeated Enter', b => { b.later(20000); b.enter(); b.later(10000) }],
  ['a startup error', b => {
    b.push({t:'broken',head:'Sign in',why:'Finish sign-in in your browser',fix:'claude'})
    assert.match(b.notice(), /Finish sign-in in your browser/)
  }],
  ['switching to a history entry', b => {
    b.push({t:'history', rows:[{goal:'earlier'}]})
    b.$('box').setSelectionRange=noop
    b.key('ArrowUp')
  }, 'earlier'],
]) {
  test(name + ' withdraws the early submission without losing the text', () => {
    const b = warming()
    cancel(b)
    b.push({t:'ready'})
    assert.deepEqual(b.sent('type'), [])
    assert.deepEqual(b.sent('answer'), [])
    assert.equal(b.$('box').value, draft)
  })
}
test('the start phrase does not open the microphone before readiness', () => {
  const { push, mics } = bar(null)
  push({t:'warming'})
  push({t:'wait', phrase:'Hey Hermes'})
  assert.equal(mics.length, 0)
  push({t:'ready', voice:'local'})
  assert.equal(mics.length, 1)
})
test('wake check needs a fresh enabled idle frame on the same stream', async () => {
  const {push, run, sent, mics} = bar('local')
  run(`
    tap=captureTap
    globalThis.AudioContext=class {
      createScriptProcessor() { return globalThis.processor={connect:none} }
      createMediaStreamSource() { return {connect:none} }
      close() { return Promise.resolve() }
    }
    globalThis.packet={inputBuffer:{getChannelData:()=>new Float32Array(512)}}
  `)
  const check = of => push({t:'wake check', of})
  const frame = () => run('processor.onaudioprocess(packet)')
  const s = stream()
  Object.assign(s.track, {enabled:true, readyState:'live'})
  push({t:'wait', phrase:'Example'})
  check(1)
  mics[0].resolve(s)
  await drain()
  frame()
  assert.deepEqual(sent('wake checked'), [])
  check(2)
  assert.deepEqual(sent('wake checked'), [])
  frame()
  frame()
  for (const change of [{enabled:false}, {muted:true}, {readyState:'ended'}]) {
    Object.assign(s.track, {enabled:true, muted:false, readyState:'live'}, change)
    check(3)
    frame()
  }
  s.track.readyState='live'
  check(4)
  frame()
  check(5)
  push({t:'wait', phrase:'', on:false})
  frame()
  assert.deepEqual(sent('wake checked'), [{t:'wake checked', of:2},{t:'wake checked', of:4}])
})

test('hanging up retires both meters and the local playback track, not the next call', async () => {
  const {run, mics} = bar('local')
  run(`
    meter=captureMeter; roughly=none
    const connected=new Set(), playing=new Set(), pending=new Set()
    const audio=ctx; sound=async()=>{ctx=audio}
    ctx.close=()=>pending.clear()
    ctx.createAnalyser=()=>({})
    ctx.createMediaStreamSource=stream=>({connect(){connected.add(stream);pending.add(stream)},disconnect(){connected.delete(stream)}})
    ctx.createMediaStreamDestination=()=>{
      const track={stop(){playing.delete(track)}}
      playing.add(track)
      return {stream:{getTracks:()=>[track]}}
    }
  `)
  for (let i=0; i<2; i++) {
    const call=run('call()')
    mics[i].resolve(stream())
    await call
    assert.equal(run('connected.size'), 2)
    assert.equal(run('playing.size'), 1)
    run('hang()')
    assert.equal(run('connected.size'), 0)
    assert.equal(run('playing.size'), 0)
    assert.equal(run('pending.size'), 0)
  }
})

function player() {
  const ui = bar('local')
  ui.run(`globalThis.atob = s => s
    pc = {}
    ctx = {currentTime: 0, destination: {}, routed: true, output: '',
      decodeAudioData: async bytes => ({duration: 4}),
      createGain: () => ({connect(){}, gain:{setTargetAtTime(){}}}),
      createBufferSource: () => ({connect(){}, start(){}, stop(){this.onended()}})}`)
  return ui
}
test('playback failure drops only the broken sentence and never reports it as heard', async () => {
  for (const fail of ['ctx.decodeAudioData=async()=>{throw Error()}', 'ctx.decodeAudioData=()=>{throw Error()}',
                      'ctx.createBufferSource=()=>({connect(){},start(){throw Error()}})']) {
    const {push,run,sent} = player()
    run('const saved={...ctx};'+fail)
    push({t:'speak',n:1,wav:'A'})
    await drain()
    assert.deepEqual(sent('spoke'), [{t:'spoke',n:1,failed:true}])
    assert.ok(run('!play'))
    run('Object.assign(ctx,saved)')
    push({t:'speak',n:2,wav:'B'})
    await drain()
    run('play.s.onended()')
    await drain()
    assert.deepEqual(sent('spoke').slice(1), [{t:'spoke',n:2},{t:'spoke',n:2,over:true}])
  }
})
test('playback failure after Stop cannot acknowledge a later call', async () => {
  const {push,run,sent} = player()
  run('ctx.decodeAudioData=()=>new Promise((resolve,reject)=>{globalThis.rejectOld=reject})')
  push({t:'speak',n:1,wav:'A'})
  await drain()
  push({t:'speak',stop:true})
  run('ctx.decodeAudioData=async()=>({duration:4})')
  push({t:'speak',n:1,wav:'B'})
  await drain()
  run('rejectOld(Error())')
  await drain()
  assert.deepEqual(sent('spoke'), [{t:'spoke',n:1}])
  run('play.s.onended()')
  await drain()
  assert.deepEqual(sent('spoke').at(-1), {t:'spoke',n:1,over:true})
})
test('playback interruption preserves progress and permits a genuine finish on resume', async () => {
  const {push,run,sent} = player()
  push({t:'speak',n:1,wav:'A'})
  await drain()
  run('ctx.currentTime=1;hold()')
  await drain()
  assert.deepEqual(sent('paused'), [{t:'paused',n:1,heard:0.25}])
  assert.deepEqual(sent('spoke'), [{t:'spoke',n:1}])
  push({t:'speak',go:true})
  run('play.s.onended()')
  await drain()
  assert.deepEqual(sent('spoke'), [{t:'spoke',n:1},{t:'spoke',n:1,over:true}])
})
test('direct requests show the harness and its receipt without a reply target or an extra send', () => {
  const { push, run, sent, later } = bar('none')
  const request = {t:'agent', app:'Hermes Agent', id:'request-1'}
  push({...request, do:'progress', step:'Checking status'})
  assert.equal(run("glance.ariaLabel"), 'Hermes Agent: Checking status')
  push({...request, do:'status', ok:true, step:'2 sessions active', text:'Private details for speech'})
  assert.equal(run("glance.ariaLabel"), 'Hermes Agent: 2 sessions active')
  assert.equal(run('crew.size'), 0)
  assert.equal(sent('agent').length, 0)
  later(5100)
  run('expireGlance()')
  assert.ok(run('!direct && !glance.ariaLabel'))
})
test('one handoff advances in order and late stages cannot revive it', () => {
  const { push, run } = bar('none')
  const first = {t:'agent',app:'Hermes',id:'one',do:'progress',phase:1,step:'Finding chat'}
  const second = {...first,phase:2,step:'Sending'}
  const end = {...first,do:'status',ok:true,step:'Sent'}
  push(first)
  assert.equal(run('glance.ariaLabel'), 'Hermes: Finding chat')
  push(second)
  push(first)
  assert.equal(run('glance.ariaLabel'), 'Hermes: Sending')
  push(end)
  push(second)
  assert.equal(run('glance.ariaLabel'), 'Hermes: Sent')
  push({...first,id:'two'})
  push(second)
  push(end)
  assert.equal(run('glance.ariaLabel'), 'Hermes: Finding chat')
})
test('a late result cannot repaint a new request or a stopped one', () => {
  const { push, run } = bar('none')
  const a = {t:'agent', app:'T3 Code', id:'first', do:'progress', step:'Checking'}
  const b = {...a, id:'second', step:'Sending'}
  push(a)
  push(b)
  push({...a, do:'status', ok:true, step:'Sent'})
  assert.equal(run('glance.ariaLabel'), 'T3 Code: Sending')
  push({...b, do:'status', ok:false, step:'Project unavailable'})
  assert.equal(run('glance.ariaLabel'), 'T3 Code: Project unavailable')
  push({...b, do:'progress'})
  assert.equal(run('glance.ariaLabel'), 'T3 Code: Project unavailable')
  push({...a, id:'third'})
  push({t:'stopping'})
  push({...a, id:'third', do:'status', ok:true, step:'Sent'})
  assert.ok(run('!direct && !glance.ariaLabel'))
})
test('same-named conversations identify their own harness on the chip and keep their own replies', () => {
  const { push, run, sent } = bar('none')
  run('sized=none; card=key=>{cur=key}')
  const apps = [['OMP','OMP'], ['Hermes Agent','Hermes'], ['T3 Code','T3 Code']]
  for (const [app] of apps) {
    const chat = {t:'agent',app,id:'same',name:'Work'}
    push({...chat,do:'sent',ok:true,waiting:true})
    push({...chat,do:'answer',text:'Private reply from '+app})
  }
  assert.equal(run('boxes.size'), 3)
  for (const [app,label] of apps) {
    const key = JSON.stringify(app+'/same')
    assert.equal(run('boxes.get('+key+').lastChild.childNodes.map(n=>n.textContent).join(" ")'), label+' replied')
    assert.equal(run('boxes.get('+key+').title'), label+': replied')
    run('boxes.get('+key+').onclick()')
    assert.equal(run('cur'), app+'/same')
    assert.equal(run('crew.get(cur).name'), 'Work')
    assert.equal(run('crew.get(cur).log.at(-1).text'), 'Private reply from '+app)
  }
  assert.deepEqual(sent('agent'), [])
})
test('a conversation title cannot attribute a reply to a different harness', () => {
  const { push, run, sent } = bar('none')
  run("sized=none; A.mode='text'; tellReader=t=>{window.readBack=t}")
  for (const [app,name] of [['Codex','OMP'],['Claude','  Hermes Agent  '],['Tern','T3 Code'],
      ['Antigravity','My OMP'],['Grok Bot','ＯＭＰ'],['Claude','o. m. p.'],['Codex','T3-Code'],
      ['Grok Bot','O\u200bMP'],['Codex','Hermes'],['OMP',' OMP '],['OMP','My OMP']]) {
    push({t:'agent',app,name,id:name,do:'answer',text:'Private result'})
    const b = run('boxes.get('+JSON.stringify(app+'/'+name)+')')
    assert.equal(b.lastChild.childNodes.map(n=>n.textContent).join(' '), app+' replied')
    assert.equal(b.title, app+': replied')
    assert.equal(run('window.readBack'), app+' replied')
  }
  assert.deepEqual(sent('agent'), [])
})
test('compact harness status keeps the workspace and reply out of announcements and the dot', () => {
  const { push, run, later } = bar('none')
  run("sized=none; A.mode='text'; tellReader=t=>{window.readBack=t}")
  push({t:'agent',app:'OMP',id:'x',name:'Private workspace',do:'answer',text:'Private result'})
  assert.equal(run("window.readBack"), 'OMP replied')
  later(31000)
  run('crews()')
  assert.equal(run("$('dot').ariaLabel"), 'OMP replied')
  push({t:'agent',app:'Grok Bot',id:'legacy',name:'Research',do:'answer',text:'Another result'})
  assert.equal(run("boxes.get('Grok Bot/legacy').title"), 'Research: replied')
  assert.equal(run("boxes.get('Grok Bot/legacy').lastChild.childNodes[0].textContent"), 'Research')
  assert.equal(run("boxes.get('Grok Bot/legacy').ariaLabel"), 'Grok Bot · Research: replied')
  push({t:'agent',app:'Codex',id:'work',name:'Compose',do:'answer',text:'Private result'})
  assert.equal(run("boxes.get('Codex/work').title"), 'Compose: replied')
  assert.equal(run('window.readBack'), 'Codex · Compose replied')
})
test('one foreground line, a real reply wins, and a send alone is not completion', () => {
  const { push, run, sent } = bar('none')
  run('sized=none')
  const q = {t:'agent',app:'Hermes',id:'op',do:'progress',step:'Checking Hermes'}
  const receipt = {t:'agent',app:'Hermes Agent',id:'chat',name:'Studio',do:'sent',waiting:true,ok:true}
  push(q)
  push(receipt)
  assert.ok(run("glance.ariaLabel==='Hermes: Checking' && boxes.size===0 && !$('dot').hidden"))
  push({...receipt,do:'answer',text:'Private reply'})
  push({...q,do:'status',step:'Sent',ok:true})
  assert.ok(run("!direct && boxes.size===1 && crew.get('Hermes Agent/chat').step==='replied'"))
  push({...receipt,app:'OMP',id:'oneway',waiting:false,text:'Private message'})
  assert.equal(run('glance.ariaLabel'), 'OMP: Sent')
  assert.equal(sent('agent').length, 0)
})
test('a question, a cancelled request and a disconnection never turn into success', () => {
  const { push, run } = bar('none')
  const p = {t:'agent',do:'progress',app:'OMP',id:'op',step:'Checking OMP'}
  push(p)
  push({...p,do:'status',step:'Which one?',state:'ask',ok:false})
  assert.equal(run('glance.ariaLabel'), 'OMP: Which one?')
  push({...p,id:'next'})
  push({...p,id:'next',do:'status',state:'stopped',ok:false})
  assert.ok(run('!direct'))
  push({...p,id:'last'})
  run('hang()')
  assert.ok(run('!direct'))
})
test('other harness replies stay behind the dot during a foreground choice', () => {
  const { push, run, sent, later } = bar('none')
  run('sized=none')
  const h = {t:'agent', app:'Hermes', id:'first', do:'progress', phase:1, step:'Finding chat'}
  const chat = {t:'agent', app:'Hermes Agent', id:'old', name:'Old', do:'sent', waiting:true, ok:true}
  const o = {...h, app:'OMP', id:'second'}
  push(h)
  push(chat)
  push(o)
  push({...h, do:'status', state:'done', step:'Sent', ok:true})
  push({...chat, do:'answer', text:'The first reply'})
  assert.equal(run('glance.ariaLabel'), 'OMP: Finding chat')
  push({...o, do:'status', state:'ask', step:'Which one?', ok:false})
  later(1000)
  push({...chat, do:'needs', step:'needs you'})
  assert.equal(run('glance.ariaLabel'), 'OMP: Which one?')
  assert.ok(run("!boxes.size && !$('dot').hidden && $('dot').className==='needs'"))
  later(4100)
  run('crews()')
  assert.ok(run("!direct && boxes.get('Hermes Agent/old').title==='Hermes: needs you'"))
  assert.equal(sent('agent').length, 0)
})
test('switching back to a harness keeps a new choice visible when its older chat replies', () => {
  const { push, run, sent } = bar('none')
  run('sized=none')
  const h = {t:'agent', app:'Hermes', id:'first', do:'progress', phase:1, step:'Finding chat'}
  const chat = {t:'agent', app:'Hermes Agent', id:'old', name:'Old', do:'sent', waiting:true, ok:true}
  push(h)
  push(chat)
  push({...h, do:'status', state:'done', step:'Sent', ok:true})
  push({...h, app:'OMP', id:'second'})
  push({...h, app:'OMP', id:'second', do:'status', state:'answer', step:'Idle', ok:true})
  push({...h, id:'third'})
  push({...h, id:'third', do:'status', state:'ask', step:'Which one?', ok:false})
  push({...chat, do:'answer', text:'The first reply'})
  assert.equal(run('glance.ariaLabel'), 'Hermes: Which one?')
  assert.ok(run("!boxes.size && !$('dot').hidden && crew.get('Hermes Agent/old').step==='replied'"))
  assert.equal(sent('agent').length, 0)
})
test('only the chat that received this handoff can displace its receipt', () => {
  const { push, run, sent } = bar('none')
  run('sized=none')
  const q = {t:'agent', app:'OMP', id:'current', do:'progress', phase:1, step:'Finding chat'}
  const receipt = {t:'agent', app:'OMP', id:'build', name:'Build', do:'sent', waiting:true, ok:true}
  push({...receipt, id:'docs', name:'Docs'})
  push(q)
  push({...q, phase:2, step:'Sending'})
  push(receipt)
  push({...q, do:'status', state:'done', step:'Sent', ok:true})
  for (const kind of ['answer', 'done', 'needs', 'sent']) {
    push({...receipt, id:'docs', name:'Docs', do:kind, ok:false, waiting:false})
    assert.equal(run('glance.ariaLabel'), 'OMP: Sent')
  }
  push({...receipt, do:'answer', text:'Build passed'})
  assert.ok(run("!direct && boxes.has('OMP/build') && crew.get('OMP/build').step==='replied'"))
  assert.equal(sent('agent').length, 0)
})
test('ambiguous same-chat replies cannot replace an active handoff', () => {
  const { push, run } = bar('none')
  run('sized=none')
  const q = {t:'agent', app:'OMP', id:'current', do:'progress', phase:1, step:'Finding chat'}
  const receipt = {t:'agent', app:'OMP', id:'build', name:'Build', do:'sent', waiting:true, ok:true}
  push(q)
  push({...receipt, id:'other'})
  push({...receipt, id:'other', do:'answer', text:'A prior reply'})
  assert.equal(run('glance.ariaLabel'), 'OMP: Finding chat')
  push(receipt)
  push({...q, phase:2, step:'Sending'})
  push(receipt)
  push({...q, do:'status', state:'done', step:'Queued', ok:true})
  push({...receipt, do:'answer', text:'The first of two replies'})
  assert.equal(run('glance.ariaLabel'), 'OMP: Queued')
  assert.ok(run("crew.get('OMP/build').unread && !$('dot').hidden"))
})
test('the foreground chip respects the active speaker and clears its preview on cancellation', () => {
  const { push, run } = bar()
  run("sized=none; pc={here:true,close:none}; mood='listening'")
  const access = {t:'access', mode:'voice', answer:'usual', pace:2, shut:false}
  const p = {t:'agent', app:'OMP', id:'qa', do:'progress', phase:1, step:'Finding chat', text:'Private prompt'}
  push(access)
  push(p)
  push({...p, phase:2, step:'Sending'})
  assert.equal(run('glance.ariaLabel'), 'OMP: Sending')
  const liveMode = () => run("glance.ariaLive || (glance.role==='status'?'polite':'off')")
  assert.equal(liveMode(), 'off')
  push({...access, mode:'text'})
  push({...p, do:'status', state:'answer', ok:true, step:'Working', text:'Private answer'})
  assert.equal(liveMode(), 'polite')
  assert.equal(run('glance.ariaLabel'), 'OMP: Working')
  push({...p, id:'revoked'})
  push({...p, id:'revoked', do:'status', state:'stopped', step:'Stopped', ok:false})
  assert.ok(run('!direct && !glance.ariaLabel && crew.size===0'))
})
test('a silent foreground request follows fullscreen visibility and expires while hidden', () => {
  const { push, run, later, mics } = bar('none')
  run('sized=none; full=true; paint()')
  push({t:'silent', on:true})
  const p = {t:'agent', app:'OMP', id:'qa', do:'progress', phase:1, step:'Checking status'}
  push({t:'job', text:'Check OMP'})
  push(p)
  assert.ok(run("quiet && !$('chips').hidden && glance.ariaLabel==='OMP: Checking status'"))
  push({...p, do:'status', state:'done', ok:true, step:'Sent'})
  push({t:'result', status:'done', text:'Done: sent', ms:12})
  assert.ok(run("$('chips').hidden && $('wrap').hidden"))
  later(5500)
  run('crews(); full=false; paint()')
  assert.ok(run("!direct && !glance.ariaLabel && !$('chips').hidden"))
  assert.equal(mics.length, 0)
})
test('handed off without a reply watch never claims an answer or starts waiting', () => {
  const { push, run, later, sent } = bar('none')
  run("sized=none; $('dot').hidden=true")
  push({t:'agent',app:'Tern',id:'terminal',do:'sent',ok:true,waiting:false,dispatch_only:true,text:'Private message'})
  assert.equal(run('glance.ariaLabel'), 'Tern: Handed off')
  later(5100)
  run('crews()')
  assert.ok(run("!direct && !crew.size && !boxes.size && $('dot').hidden"))
  assert.deepEqual(sent('agent'), [])
})
test('handed off to a queue or still unverified is not evidence that the agent is answering', () => {
  for (const step of ['Queued', 'Checking delivery', 'Sent']) {
    const { push, run, later, sent } = bar('none')
    run("sized=none; $('dot').hidden=true")
    const op = {t:'agent',app:'OMP',id:'op'}
    const chat = {t:'agent',app:'OMP',id:'chat',name:'Studio'}
    push({...op,do:'progress',phase:1,step:'Finding chat'})
    push({...op,do:'progress',phase:2,step:'Sending'})
    push({...chat,do:'sent',ok:true,waiting:true})
    push({...op,do:'status',ok:true,state:'done',step})
    assert.equal(run('glance.ariaLabel'), 'OMP: '+step)
    later(5100)
    run('crews()')
    assert.equal(run("boxes.get('OMP/chat').title"), 'OMP: waiting for reply')
    later(30000)
    run('crews()')
    assert.equal(run("$('dot').ariaLabel"), 'OMP waiting for reply')
    push({...chat,do:'needs'})
    assert.equal(run("boxes.get('OMP/chat').title"), 'OMP: needs you')
    push({...chat,do:'dropped'})
    assert.ok(run("!crew.size && !boxes.size && $('dot').hidden"))
    assert.deepEqual(sent('agent'), [])
  }
})
test('handed off then lost the reply watch never claims non-delivery', () => {
  const { push, run, later, sent } = bar('none')
  run('sized=none')
  const op = {t:'agent',app:'Hermes',id:'op'}
  const chat = {t:'agent',app:'Hermes Agent',id:'chat',name:'Studio'}
  push({...op,do:'progress',phase:1,step:'Finding chat'})
  push({...op,do:'progress',phase:2,step:'Sending'})
  push({...chat,do:'sent',ok:true,waiting:true})
  push({...op,do:'status',ok:true,state:'done',step:'Sent'})
  assert.equal(run('glance.ariaLabel'), 'Hermes: Sent')
  push({...chat,do:'sent',ok:false,waiting:false,why:'the reply could not be read'})
  assert.ok(run('!direct'))
  assert.equal(run("boxes.get('Hermes Agent/chat').title"), 'Hermes: couldn’t verify')
  assert.equal(run("crew.get('Hermes Agent/chat').log.at(-1).text"), 'The reply could not be read.')
  later(31000)
  run('crews()')
  assert.equal(run("$('dot').className"), 'failed')
  assert.deepEqual(sent('agent'), [])
})
test('handed off and promised work can expire without a completed answer', () => {
  const { push, run, later, sent } = bar('none')
  run("sized=none; $('dot').hidden=true")
  const chat = {t:'agent',app:'OMP',id:'chat',name:'Studio'}
  push({...chat,do:'sent',ok:true,waiting:true})
  push({...chat,do:'answer',more:true,text:'I will check.'})
  assert.equal(run("boxes.get('OMP/chat').title"), 'OMP: on it')
  later(2*3600000 + 1000)
  push({...chat,do:'dropped'})
  assert.ok(run("!direct && !crew.size && !boxes.size && $('dot').hidden"))
  assert.deepEqual(sent('agent'), [])
})
test('without narration the answer or follow-up question replaces the last wait in a live call', async () => {
  const { push, run, mics, sent, $ } = bar('local')
  const call = run('call()')
  mics[0].resolve(stream())
  await call
  push({t:'answer',of:sent('offer')[0].of,sdp:'local'})
  for (const [status,text] of [
    ['answer','About twenty minutes.'], ['ask','Which station?'],
    ['answer','The local service takes twenty minutes to the old station, but the new station across town is closed until nine tomorrow morning.']
  ]) {
    push({t:'job',text:'How far is the station?'})
    push({t:'thinking',web:true})
    push({t:'result',status,text,ms:550,unsaid:true})
    assert.equal($('line').textContent || $('line').childNodes.map(n=>n.textContent).join(' '), text)
    assert.equal($('main').hidden, true)
  }
})
for (const quiet of [false, true]) {
  test('a spoken choice keeps all numbered destinations without opening a card, quiet=' + quiet, async () => {
    const { push, run, mics, sent, $, later } = bar('local')
    const call = run('call()')
    mics[0].resolve(stream())
    await call
    push({t:'answer',of:sent('offer')[0].of,sdp:'local'})
    const q = {t:'agent',app:'OMP',id:'which'}
    const text = 'Which OMP chat? 1. North storefront integration and checkout, 2. Summer catalogue order processing, 3. Photographer follow up, 4. Press review.'
    push({t:'job',text:'Hey OMP check the build'})
    push({...q,do:'progress',step:'Finding chat',phase:1})
    push({...q,do:'status',state:'ask',step:'Which one?',ok:false})
    push({t:'result',status:'ask',text,ms:120,unsaid:quiet})
    assert.equal(run('glance.ariaLabel'), 'OMP: Which one?')
    assert.equal($('line').textContent, text)
    if (!quiet) {
      push({t:'said',text:'Which OMP chat?',final:false})
      assert.equal(run('text[0]'), text)
    }
    push(quiet ? {t:'saying',text,quiet:true} : {t:'said',text,final:true})
    later(5100)
    run('expireGlance();paint()')
    assert.equal($('line').className, 'all')
    assert.equal($('line').textContent, text)
    assert.ok(run("live() && !holding && !cur && !typing && !busy && $('ask').hidden && !$('words').hidden"))
    push({t:'heard',text:'the second one',final:true})
    assert.equal(run('text[0]'), 'the second one')
    assert.equal($('line').className, '')
    push({t:'job',text:'the second one'})
    push({...q,id:'deliver',do:'progress',step:'Finding chat',phase:1})
    push({...q,id:'deliver',do:'progress',step:'Sending',phase:2})
    push({...q,id:'session2',do:'sent',ok:true,waiting:false})
    push({...q,id:'deliver',do:'status',state:'done',step:'Sent',ok:true})
    push({t:'result',status:'done',text:'Sent to OMP.',ms:160})
    assert.equal(run('glance.ariaLabel'), 'OMP: Sent')
    assert.ok(run('!holding && !cur && !typing && !crew.size'))
    for (const event of ['agent','answer','type']) assert.deepEqual(sent(event), [])
  })
}
for (const voice of ['spoken', 'quiet']) {
  for (const phase of ['stopping', 'after Stop']) {
    test('delayed agent speech keeps foreground priority during ' + phase + ', ' + voice, async () => {
      const { push, run, mics, sent, $, later } = bar('local')
      const call = run('call()')
      mics[0].resolve(stream())
      await call
      push({t:'answer',of:sent('offer')[0].of,sdp:'local'})
      run('sized=none')
      const q = {t:'agent',app:'OMP',id:'old'}
      const chat = {t:'agent',app:'OMP',id:'chat',name:'Build'}
      push({t:'job',text:'Hey OMP check the build'})
      push({...q,do:'progress',step:'Finding chat',phase:1})
      push({...q,do:'progress',step:'Sending',phase:2})
      push({...chat,do:'sent',waiting:true,ok:true})
      push({t:'stopping'})
      if (phase !== 'stopping') push({t:'result',status:'stopped',text:'Stopped.',ms:250})
      later(300)
      push({...q,do:'status',state:'done',ok:true,step:'Sent'})
      push({...chat,do:'answer',text:'Six tests passed.'})
      assert.ok(run("!direct && crew.get('OMP/chat').unread"))
      const expected = phase === 'after Stop' ? 'Stopped.' : 'Stopping'
      const line = () => $('line').childNodes.map(n => n.textContent).join(' ')
      assert.equal(line(), expected)
      const text = 'Build says: Six tests passed.'
      push({t:'saying',text})
      push(voice === 'quiet' ? {t:'saying',text,quiet:true} : {t:'said',text,final:true})
      assert.deepEqual([line(), $('main').disabled], [expected, phase === 'stopping'])
      assert.ok($('cap').ariaLabel.endsWith('stopped'))
      if (phase === 'after Stop') {
        push({t:'job',text:'Open Calculator'})
        assert.equal(line(), 'Open Calculator')
        assert.ok($('cap').ariaLabel.endsWith('working'))
        assert.equal($('main').textContent, 'Stop')
        const text = 'Opening Calculator now.'
        push(voice === 'quiet' ? {t:'saying',text,quiet:true} : {t:'said',text,final:true})
        assert.equal(line(), text)
      }
      assert.deepEqual(sent('agent'), [])
    })
  }
}
for (const quiet of [false, true]) {
  test('marked replies leave the next job and its question in front, quiet=' + quiet, async () => {
    const { push, run, mics, sent, $, later } = bar('local')
    const call = run('call()')
    mics[0].resolve(stream())
    await call
    push({t:'answer',of:sent('offer')[0].of,sdp:'local'})
    run('sized=none')
    const old = {t:'agent',app:'OMP',id:'old'}
    const chat = {t:'agent',app:'OMP',id:'chat',name:'Build'}
    const speech = quiet ? {t:'saying',quiet:true} : {t:'said',final:true}
    push({t:'job',text:'Hey OMP check the build'})
    push({...old,do:'progress',step:'Finding chat',phase:1})
    push({...old,do:'progress',step:'Sending',phase:2})
    push({...chat,do:'sent',ok:true,waiting:true})
    push({t:'stopping'})
    push({t:'result',status:'stopped',text:'Stopped.',ms:100})
    push({t:'job',text:'Open Calculator'})
    push({...old,do:'status',state:'done',step:'Sent',ok:true})
    push({...chat,do:'answer',text:'Six tests passed.'})
    if (!quiet) push({t:'said',text:'Build says',final:false,agentReply:true})
    assert.equal(run('text[0]'), 'Open Calculator')
    push({...speech,text:'Build says: Six tests passed.',agentReply:true})
    assert.equal($('line').childNodes[0].textContent, 'Open Calculator')
    assert.ok(run("!direct && !late && crew.get('OMP/chat').unread"))
    assert.equal($('main').disabled, false)
    for (const agentReply of [undefined,false,'true']) {
      const current = 'Opening Calculator ' + String(agentReply)
      push({...speech,text:current,agentReply})
      assert.equal(run('text[0]'), current)
    }
    push({t:'result',status:'done',text:'Done: Opened Calculator.',ms:120})
    push({...speech,text:'Build says: Another reply.',agentReply:true,replySequence:2})
    assert.equal(run('text[0]'), 'Build says: Another reply.')
    push({t:'job',text:'Open Calculator'})
    push({t:'saying',text:'Queued answer',agentReply:true,replySequence:3})
    push({t:'result',status:'done',text:'Done: Opened Calculator.',ms:100})
    const displayed=run('text[0]')
    for(const replySequence of [2,3]){
      push({...speech,text:'Queued answer',agentReply:true,replySequence})
      assert.equal(run('text[0]'),displayed)
    }
    push({...speech,text:'Queued answer',agentReply:true,replySequence:4})
    assert.equal(run('text[0]'),'Queued answer')
    const q = {t:'agent',app:'Hermes',id:'which'}
    const text = 'Which chat? 1. Design. 2. Review.'
    push({t:'job',text:'Ask Hermes to check the build'})
    push({...q,do:'progress',step:'Finding chat',phase:1})
    push({...q,do:'status',state:'ask',step:'Which one?',ok:false})
    push({t:'result',status:'ask',text,ms:100})
    push({...speech,text})
    later(5100)
    run('expireGlance()')
    push({...speech,text:'Build says: A late reply.',agentReply:true})
    assert.equal(run('text[0]'), text)
    assert.deepEqual(sent('agent'), [])
  })
}
test('the text reader still receives a marked final reply behind a busy line', () => {
  const { push, run } = bar('none')
  run("A.mode='text'")
  push({t:'job',text:'Open Calculator'})
  push({t:'said',text:'First',agentReply:true,final:false})
  push({t:'said',text:'First reply',agentReply:true,final:true})
  push({t:'saying',text:'Second reply',quiet:true,agentReply:true})
  assert.equal(run('text[0]'), 'Open Calculator')
  assert.deepEqual(Array.from(run('WAITING.aloud')), ['First reply','Second reply'])
})
test('a short job keeps the limited Claude sign-in action until the plan changes', () => {
  const { $, push, sent, later } = bar('none')
  const main = $('main')
  push({t: 'limited', on: true, fix: 'claude', text: 'Sign in with a Claude plan'})
  assert.equal(main.textContent, 'Sign in')
  $('write').click()
  $('box').value = 'open the calculator'
  $('box').oninput()
  assert.equal(main.textContent, 'Send')
  main.click()
  assert.deepEqual(sent('type'), [{t: 'type', text: 'open the calculator'}])
  push({t: 'job', text: 'open the calculator'})
  assert.equal(main.textContent, 'Stop')
  push({t: 'result', status: 'done', text: 'Done: opened calculator', ms: 30})
  later(800)
  assert.equal(main.textContent, 'Sign in')
  main.click()
  assert.deepEqual(sent('signin'), [{t: 'signin', who: 'claude'}])
  push({t: 'limited', on: true, fix: '', text: 'Check Claude settings'})
  assert.equal(main.textContent, 'Type')
  push({t: 'limited', on: true, fix: 'claude', text: 'Sign in with a Claude plan'})
  push({t: 'job', text: 'start timer'})
  main.click()
  assert.deepEqual(sent('stop'), [{t: 'stop'}])
  push({t: 'limited', on: false, fix: '', text: 'Everything works again'})
  push({t: 'result', status: 'stopped', text: 'Stopped', ms: 50})
  assert.equal(main.textContent, 'Type')
})
test('a transient Try anyway action still clears when a job starts', () => {
  const { $, push } = bar('none')
  push({t: 'limited', on: true, fix: 'anyway', text: 'No connection to Claude'})
  assert.equal($('main').textContent, 'Try anyway')
  push({t: 'job', text: 'start timer'})
  push({t: 'result', status: 'done', text: 'Done: started timer', ms: 30})
  assert.equal($('main').textContent, 'Type')
})
for (const phase of ['microphone', 'answer']) {
  test('work controls during pending ' + phase, async () => {
    const { $, run, push, mics, later, sent, enter } = bar()
    const call = run('call()')
    const current = stream()
    if (phase === 'answer') { mics[0].resolve(current); await call }
    $('write').click()
    $('box').value = 'first draft'
    $('box').oninput()
    assert.equal($('main').textContent, 'Send')
    $('main').click()
    push({t: 'job', text: 'first draft'})
    $('write').click()
    $('box').value = 'next task'
    $('box').oninput()
    for (const yes of [true, false]) {
      const of = yes ? 'q1' : 'q2'
      push({t: 'hold', what: 'Keep preview', of})
      later(700)
      $(yes ? 'yes' : 'no').click()
      push({t: 'held', yes})
      assert.equal($('box').value, 'next task')
    }
    assert.deepEqual(sent('answer'), [{t: 'answer', of: 'q1', yes: true}, {t: 'answer', of: 'q2', yes: false}])
    assert.equal($('main').textContent, 'Stop')
    $('main').click()
    push({t: 'stopping'})
    assert.equal($('main').disabled, true)
    assert.deepEqual(sent('stop'), [{t: 'stop'}])
    push({t: 'result', status: 'stopped', text: 'Stopped', ms: 10})
    enter()
    if (phase === 'microphone') { mics[0].resolve(current); await call }
    push({t: 'failed', of: sent('offer')[0].of, why: 'Connection dropped'})
    assert.deepEqual(sent('type').map(m => m.text), ['first draft', 'next task'])
    assert.equal(current.track.stops, 1)
  })
}
test('late microphone after sleep is released without a new offer', async () => {
  const { run, mics, push, sent } = bar()
  const old = run('call()'), stale = stream()
  push({t: 'ended', why: 'Asleep', kept: true})
  mics[0].resolve(stale)
  await old
  assert.equal(stale.track.stops, 1)
  assert.deepEqual(sent('offer'), [])
  assert.ok(run('!pc&&!mic&&!opening'))
})
test('late rejection of the previous remote description leaves the replacement call alone', async () => {
  const { run, mics, push, peers, sent } = bar()
  const first = run('call()')
  mics[0].resolve(stream())
  await first
  const of = sent('offer')[0].of
  push({t: 'answer', of, sdp: 'fake'})
  push({t: 'ended', why: 'Dropped', kept: true})
  push({t: 'again', back: true})
  const current = stream()
  mics[1].resolve(current)
  await drain()
  peers[1].dc.onopen()
  push({t: 'failed', of, why: 'Late'})
  peers[0].answer.reject(new Error('Late failure'))
  await drain()
  assert.equal(current.track.stops, 0)
  assert.ok(run('live()'))
  assert.equal(sent('end').length, 0)
})
test('without a microphone the call key says so over the box, every time', async () => {
  const { $, run, push, mics, sent } = bar('local')
  $('told').children = [element(), element()]
  $('told').lastElementChild = $('told').children[1]
  run('above=captureAbove; globalThis.T=T')
  const over = () => $('told').hidden ? '' : $('told').children.map(e => e.textContent).filter(Boolean).join(' / ')
  push({t: 'key', name: 'Ctrl + Alt + L', write: 'Ctrl + Alt + K'})
  push({t: 'write'})
  assert.equal(over(), '', 'a microphone is here: nothing to say')
  run('write(false)')
  await drain()
  run('navigator.mediaDevices.enumerateDevices=async()=>[]')
  await run('plugged(true)')
  const none = 'No microphone found. Plug one in, or press Ctrl + Alt + K and type'
  for (let i = 0; i < 2; i++) {
    push({t: 'toggle'})
    await drain()
    assert.ok(run('typing'))
    assert.equal(over(), none, 'press ' + i)
    run('write(false)')
  }
  push({t: 'write'})
  assert.equal(over(), '', 'he has read it, and asked for the box himself')
  run('write(false)')
  run("navigator.mediaDevices.enumerateDevices=async()=>[{kind:'audioinput'}]")
  push({t: 'toggle'})
  await drain()
  assert.equal(mics.length, 1, 'plugged in: the same key calls')
  assert.deepEqual(sent('offer'), [])
})
test('a second press withdraws the pending microphone request', async () => {
  const { push, mics, sent, run } = bar()
  const stale = stream()
  push({t: 'toggle'})
  push({t: 'toggle'})
  mics[0].resolve(stale)
  await drain()
  assert.equal(stale.track.stops, 1)
  assert.deepEqual(sent('offer'), [])
  assert.ok(run('!mic&&!pc&&!opening'))
})
test('a failed older microphone request cannot end a newer one', async () => {
  const { run, push, mics, sent } = bar()
  const old = run('call()')
  push({t: 'ended', why: 'Dropped', kept: true})
  push({t: 'again', back: true})
  assert.equal(mics.length, 2)
  mics[0].reject(new Error('Expired microphone'))
  await old
  assert.ok(run('opening'))
  mics[1].resolve(stream())
  await drain()
  assert.equal(sent('offer').length, 1)
  assert.deepEqual(sent('end'), [])
})
test('stale remote audio, open and failure callbacks cannot attach to a later peer', async () => {
  const { run, push, peers, mics, sent } = bar()
  const first = run('call()')
  mics[0].resolve(stream())
  await first
  const of = sent('offer')[0].of
  push({t: 'ended', why: 'Dropped', kept: true})
  push({t: 'failed', of, why: 'Late failure'})
  assert.deepEqual(sent('end'), [])
  push({t: 'again', back: true})
  mics[1].resolve(stream())
  await drain()
  peers[0].ontrack({streams: [stream()]})
  peers[0].dc.onopen()
  push({t: 'answer', of, sdp: 'old'})
  assert.equal(peers[1].answer, undefined)
  assert.equal(peers[1].sound, undefined)
  assert.deepEqual(sent('open'), [])
})
test('current remote failure closes exactly its own stream and preserves a pending question', async () => {
  const { run, push, peers, mics, sent, $, later } = bar()
  const call = run('call()'), current = stream()
  mics[0].resolve(current)
  await call
  push({t: 'job', text: 'Try this'})
  push({t: 'hold', what: 'Keep preview', of: 'q3'})
  push({t: 'answer', of: sent('offer')[0].of, sdp: 'bad'})
  peers[0].answer.reject(new Error('Current failure'))
  await drain()
  assert.ok(run('!pc&&!mic&&!opening&&holding&&!!busy'))
  assert.equal(current.track.stops, 1)
  assert.deepEqual(sent('end'), [{t: 'end', dropped: true, back: false}])
  later(700)
  $('no').click()
  assert.deepEqual(sent('answer'), [{t: 'answer', of: 'q3', yes: false}])
})
test('timeout reconnect preserves work and a pending question until the user answers', async () => {
  const { run, push, peers, mics, sent, $, later } = bar()
  const call = run('call()')
  mics[0].resolve(stream())
  await call
  peers[0].dc.onopen()
  push({t: 'job', text: 'Compare examples'})
  push({t: 'hold', what: 'Keep preview', of: 'q4'})
  const card = run('text[0]')
  push({t: 'again'})
  assert.ok(run('holding&&!!busy'))
  assert.equal(run('text[0]'), card)
  assert.deepEqual(sent('end'), [{t: 'end', dropped: true, back: false}])
  later(700)
  $('yes').click()
  push({t: 'held', yes: true})
  assert.deepEqual(sent('answer'), [{t: 'answer', of: 'q4', yes: true}])
  $('main').click()
  assert.deepEqual(sent('stop'), [{t: 'stop'}])
  mics[1].resolve(stream())
  await drain()
  peers[1].dc.onopen()
  assert.equal(sent('open').length, 2)
  assert.equal(sent('answer').length, 1)
  assert.equal(sent('stop').length, 1)
})
test('fresh conversation still ends the old call and retains mute', async () => {
  const { run, push, peers, mics, sent } = bar()
  const call = run('call()')
  mics[0].resolve(stream())
  await call
  peers[0].dc.onopen()
  run('hush(true)')
  push({t: 'again', fresh: true})
  assert.deepEqual(sent('end'), [{t: 'end'}])
  const current = stream()
  mics[1].resolve(current)
  await drain()
  peers[1].dc.onopen()
  assert.equal(current.track.enabled, false)
  assert.ok(run('muted&&live()'))
})
test('negotiation rejected after hangup leaves the next negotiation intact', async () => {
  const delayed = pending()
  const { run, push, peers, mics, sent } = bar('chatgpt', delayed)
  const call = run('call()')
  mics[0].resolve(stream())
  await drain()
  assert.equal(peers.length, 1)
  push({t: 'ended', why: 'Dropped', kept: true})
  push({t: 'again', back: true})
  assert.equal(mics.length, 2)
  mics[1].resolve(stream())
  await drain()
  delayed.reject(new Error('Late offer'))
  await call
  assert.equal(sent('offer').length, 1)
  assert.equal(peers[1].closed, undefined)
  assert.deepEqual(sent('end'), [])
})
test('local call opens normally, tap again while acquiring a mic cancels only that attempt', async () => {
  const { run, push, mics, sent } = bar('local')
  function tap() {
    push({t: 'talk', on: true})
    push({t: 'talk', on: false, held: false})
  }
  tap()
  tap()
  const stale = stream()
  mics[0].resolve(stale)
  await drain()
  assert.equal(stale.track.stops, 1)
  assert.equal(sent('offer').length, 0)
  tap()
  mics[1].resolve(stream())
  await drain()
  assert.equal(sent('offer')[0].sdp, 'here')
  push({t: 'answer', of: sent('offer')[0].of, sdp: 'local'})
  assert.ok(run('live()&&pc.here'))
  assert.equal(sent('open').length, 1)
})
test('stale timeout after an explicit end cannot start a new microphone request', async () => {
  const { run, push, peers, mics, sent } = bar()
  const call = run('call()')
  mics[0].resolve(stream())
  await call
  peers[0].dc.onopen()
  push({t: 'toggle'})
  push({t: 'again'})
  assert.equal(mics.length, 1)
  assert.deepEqual(sent('end'), [{t: 'end'}])
})
