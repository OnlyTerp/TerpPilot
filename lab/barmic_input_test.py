"""Choosing and testing audio input in Settings and the bar, with simulated microphones.
    python lab/barmic_input_test.py"""
import tomllib
from pathlib import Path
from here import ROOT
from barmic_test import FAKE, PAGE, check, run


def microphones(chrome):
    """The microphone picked in Settings, in both pages. Every microphone here is an oscillator: nothing is opened."""
    context = chrome.new_context(viewport=dict(width=520, height=680)); policy = "default-src 'none'; script-src 'unsafe-inline'{}; style-src 'unsafe-inline'; font-src data:; connect-src 'self' ws://127.0.0.1:80; media-src blob: 'self'; img-src data:"
    def serve(r):
        name = "panel.html" if "/panel" in r.request.url else "capsule.html"          # with the rules app.py sends along
        r.fulfill(path=PAGE.with_name(name), content_type="text/html", headers={"Content-Security-Policy": policy.format(" blob:" if name == "capsule.html" else "")})
    context.route("**/*", serve)
    context.add_init_script(FAKE + """
    window.BAD=[];document.addEventListener('securitypolicyviolation',e=>BAD.push(e.violatedDirective));
    window.list=['default','communications','desk','twin','usb',''];window.USUAL='desk';window.OPENED=[];window.REQUESTS=[];window.GATE=null;
    const named={usb:'Headset'},real=id=>id==='default'?USUAL:id;
    navigator.mediaDevices.enumerateDevices=async()=>[{kind:'audiooutput',deviceId:'speaker',label:'Speaker',groupId:'s'},...list.map(deviceId=>({kind:'audioinput',deviceId,label:named[real(deviceId)]||'Desk',groupId:real(deviceId)}))];
    navigator.mediaDevices.getUserMedia=async({audio})=>{
      const id=audio.deviceId?.exact||'';REQUESTS.push(id);if(GATE)await GATE;
      if(WRONG)throw new DOMException('no',WRONG);
      if(id&&!list.includes(id))throw Object.assign(new Error('gone'),{name:'OverconstrainedError'});
      if(!id&&!list.includes(USUAL))throw new DOMException('no','NotFoundError');
      const c=new AudioContext(),o=c.createOscillator(),g=c.createGain(),d=c.createMediaStreamDestination();g.gain.value=window.QUIET?0:.3;o.connect(g).connect(d);o.start();
      const t=d.stream.getAudioTracks()[0];OPENED.push({id,on:id||USUAL,audio:JSON.parse(JSON.stringify(audio)),t});return d.stream};
    window.openNow=()=>OPENED.filter(x=>x.t.readyState==='live').map(x=>x.id);
    window.plug=(ids,usual=USUAL)=>{list=ids;USUAL=usual;for(const x of OPENED)if(x.t.readyState==='live'&&!ids.includes(x.on)){x.t.stop();x.t.dispatchEvent(new Event('ended'))}
      navigator.mediaDevices.dispatchEvent(new Event('devicechange'))};
    """)
    panel, bar = context.new_page(), context.new_page(); wrong = []
    for p in (panel, bar): p.on("pageerror", lambda e: wrong.append(str(e)))
    def wait(p, code, ms=5000):          # as Bar.wait: a string that the page itself would have to read is against its rules
        return p.evaluate("async ms=>{const end=performance.now()+ms;while(!(" + code + ")){if(performance.now()>=end)return false;await new Promise(r=>setTimeout(r,16))}return true}", ms)
    say = lambda **m: bar.evaluate("m=>S.onmessage({data:JSON.stringify(m)})", m)
    panel.goto("http://127.0.0.1/panel?preview&k=x#settings"); bar.goto("http://127.0.0.1/?k=x"); bar.wait_for_timeout(100)
    pick, test, note = panel.get_by_role("combobox", name="Audio input", exact=True), panel.locator('[data-k="test input"]'), panel.locator(".inputs + p")
    shown = lambda want: wait(panel, f"document.querySelector('select.input')?.options.length>1&&document.querySelector('select.input').value==={want!r}&&!document.querySelector('[data-k=\"test input\"]').hasAttribute('aria-disabled')")

    # ---- Settings: what is listed, and what is kept
    shown(""); check("before the page knows whether Silent is on there is no test", test.is_disabled()); panel.evaluate("testMic()"); check("  not even by a stray click", panel.evaluate("!REQUESTS.length&&!micTrial"))
    toggle = panel.get_by_role("switch", name="Silent", exact=True)
    panel.evaluate("ws=new WebSocket();on({t:'settings',silent:false});ws.readyState=3;testMic()")
    check("a disconnected panel cannot test", panel.evaluate("!REQUESTS.length&&!micTrial"))
    panel.evaluate("ws=new WebSocket();on({t:'settings',size:100});testMic()")
    check("the new connection needs its own Silent state", panel.evaluate("!REQUESTS.length&&!micTrial"))
    panel.evaluate("on({t:'settings',silent:false})"); toggle.click(); toggle.click(); panel.evaluate("testMic()")
    check("local toggles cannot authorize the mic", panel.evaluate("!REQUESTS.length&&!micTrial"))
    panel.evaluate("on({t:'settings',silent:false})"); shown("")
    check("microphones: only named ones and the Windows default, once each", pick.evaluate("s=>[...s.options].map(o=>o.value+'='+o.text)") == ["=Windows default", "desk=Desk", "twin=Desk (2)", "usb=Headset"], pick.evaluate("s=>[...s.options].map(o=>o.value+'='+o.text)"))
    check("  and listing them opens none", panel.evaluate("OPENED.length") == 0 and bar.evaluate("OPENED.length") == 0)
    pick.focus(); panel.keyboard.press("Tab"); check("Tab goes from the microphone to Test mic", panel.evaluate("document.activeElement.textContent") == "Test mic")
    pick.select_option("usb"); panel.reload(); panel.evaluate("ws=new WebSocket();on({t:'settings',silent:false})"); check("the chosen microphone is still there after a restart of the page", shown("usb") and panel.evaluate("localStorage.terpInput") == "usb" and panel.evaluate("OPENED.length") == 0)
    # ---- Test mic
    test.focus(); panel.keyboard.press("Enter"); wait(panel, "micTrial?.level>0"); level = panel.get_by_role("meter", name="Microphone level")
    check("Test mic opens the chosen one and nothing else", panel.evaluate("OPENED.map(x=>x.audio)") == [dict(deviceId=dict(exact="usb"))], panel.evaluate("OPENED.map(x=>x.audio)"))
    check("  and shows how loud it is", level.is_visible() and int(level.get_attribute("aria-valuenow")) > 3 and note.inner_text() == "Say something" and test.inner_text() == "Stop", (level.get_attribute("aria-valuenow"), note.inner_text()))
    panel.evaluate("on({t:'key',name:'Ctrl + Alt + J'})"); shown("usb")
    check("a settings refresh keeps the test, its button and the keyboard", panel.evaluate("document.activeElement.dataset.k") == "test input" and test.inner_text() == "Stop" and level.is_visible() and panel.evaluate("openNow().join()") == "usb")
    panel.keyboard.press("Enter"); check("pressed again it stops at once", panel.evaluate("openNow().length") == 0 and test.inner_text() == "Test mic" and level.is_hidden() and note.is_hidden() and panel.evaluate("document.activeElement.dataset.k") == "test input")
    panel.keyboard.press("Enter"); wait(panel, "micTrial?.timer"); began = panel.evaluate("performance.now()"); done = wait(panel, "!micTrial"); took = panel.evaluate("performance.now()") - began
    check("left alone it ends after three seconds and says what came of it", done and 2000 < took < 4500 and panel.evaluate("openNow().length") == 0 and note.inner_text() == "Your microphone works.", (took, note.inner_text()))
    panel.evaluate("window.QUIET=true;1"); test.click(); wait(panel, "micTrial?.timer"); wait(panel, "!micTrial"); check("a silent microphone does not pass", "Little or no sound" in note.inner_text(), note.inner_text()); panel.evaluate("window.QUIET=false;1")
    for name, stop in (("Silent", "on({t:'settings',silent:true})"), ("another microphone", "(s=>{s.value='desk';s.onchange()})(document.querySelector('select.input'))"), ("a microphone that comes or goes", "plug(list)"), ("leaving Settings", "go('history')")):
        test.click(); wait(panel, "micTrial?.timer"); was = panel.evaluate("openNow().length"); panel.evaluate(stop + ";1"); check(f"{name} ends the test at once", was == 1 and panel.evaluate("openNow().length===0&&!micTrial"))
        if name == "Silent": shown("usb"); check("  and with Silent there is no test", test.is_disabled()); panel.evaluate("on({t:'settings',silent:false})")
        if name == "a microphone that comes or goes": check("a device change explains why the test stopped", "Audio devices changed" in note.inner_text())
        if name == "leaving Settings": panel.evaluate("go('settings')")
        shown("usb" if name == "Silent" else "desk")
    panel.evaluate("window.GATE=new Promise(r=>window.release=r);1"); test.click(); test.click(); panel.evaluate("release();GATE=null;1"); panel.wait_for_timeout(100)
    check("stopped while Windows is still opening it: it does not stay open", panel.evaluate("openNow().length===0&&!micTrial"))
    test.click(); wait(panel, "micTrial?.timer"); n = panel.evaluate("REQUESTS.length")
    panel.evaluate("on({t:'silent',on:true});testMic()")
    check("Silent closes and blocks the test before settings arrive", panel.evaluate("!micTrial&&!openNow().length") and panel.evaluate("REQUESTS.length") == n)
    panel.evaluate("on({t:'settings',silent:false})"); shown("desk")
    panel.evaluate("window.GATE=new Promise(r=>window.release=r);1"); test.click()
    panel.evaluate("ws.readyState=3;release();GATE=null;1")
    check("disconnect during opening releases the late track", wait(panel, "!micTrial&&!openNow().length"))
    panel.evaluate("ws=new WebSocket();on({t:'settings',silent:false})"); shown("desk")
    panel.evaluate("window.WRONG='NotReadableError';1"); test.click(); wait(panel, "!micTrial"); check("another program holds it: the page says so", "Another program" in note.inner_text()); panel.evaluate("window.WRONG='';1")
    pick.select_option(""); shown(""); test.click(); wait(panel, "micTrial?.timer"); check("Windows default is tested without a device", panel.evaluate("OPENED.at(-1).audio") is True); test.click()
    # ---- how it fits
    for width, height, size in ((1280, 752, 200), (520, 680, 100), (520, 680, 200), (760, 600, 150)):
        panel.set_viewport_size(dict(width=width, height=height)); panel.evaluate("size=>{on({t:'settings',size});sized()}", size); shown(""); test.click(); wait(panel, "micTrial?.timer")
        box = panel.evaluate("""()=>{const row=document.querySelector('.inputs'),m=$('main').getBoundingClientRect();return [...row.children,row.nextElementSibling].map(e=>e.getBoundingClientRect()).every(r=>r.width>0&&r.height>0&&r.left>=m.left-1&&r.right<=m.right+1)&&$('main').scrollWidth<=$('main').clientWidth+1}""")
        check(f"the microphone, its test and the level fit at {size}% in {width} by {height}", box); test.click()
    panel.set_viewport_size(dict(width=520, height=680)); panel.evaluate("on({t:'settings',size:100})"); shown("")
    panel.emulate_media(forced_colors="active"); test.click(); wait(panel, "micTrial?.level>0")
    check("in a contrast theme the select, the button and the level have an edge", panel.evaluate("[...document.querySelector('.inputs').children].every(e=>getComputedStyle(e).borderTopStyle==='solid'&&parseFloat(getComputedStyle(e).borderTopWidth)>=1)")); test.click(); panel.emulate_media(forced_colors="none")

    # ---- the bar: a call on Windows' own choice, as it always was
    say(t="ready", learned=3, voice="local"); say(t="key", name="Ctrl + Alt + J", write="Ctrl + Alt + K"); say(t="toggle"); wait(bar, "rough?.c&&mic&&using"); say(t="answer")
    check("a call on Windows default names no device", bar.evaluate("OPENED.map(x=>'deviceId' in x.audio)") == [False, False], bar.evaluate("OPENED.map(x=>x.audio)"))
    bar.evaluate("window.before_=mic;plug(list,'usb');1")
    check("  and follows Windows to another microphone", wait(bar, "mic!==before_&&OPENED.filter(x=>x.t.readyState==='live').length===2&&rough?.c") and bar.evaluate("OPENED.filter(x=>x.t.readyState==='live').every(x=>x.id===''&&x.on==='usb')&&!!pc"), bar.evaluate("OPENED.map(x=>[x.id,x.on,x.t.readyState])"))
    # ---- another one in the middle of the call
    bar.evaluate("window.before_=mic;window.call_=pc;1"); pick.select_option("desk")
    check("picked in Settings during a call: both ways to hear use that one", wait(bar, "mic!==before_&&rough?.c&&openNow().join()==='desk,desk'") and bar.evaluate("pc===call_&&before_.getAudioTracks()[0].readyState==='ended'"), bar.evaluate("openNow()"))
    check("  the clean one and the one as it is, each with the same exact device", bar.evaluate("OPENED.slice(-2).map(x=>x.audio)") == [dict(deviceId=dict(exact="desk"), echoCancellation=x, noiseSuppression=x, autoGainControl=x) for x in (True, False)], bar.evaluate("OPENED.slice(-2).map(x=>x.audio)"))
    n = bar.evaluate("OPENED.length"); bar.evaluate("plug(list,'twin');1"); bar.wait_for_timeout(1000); check("  and Windows changing its own choice is none of its business", bar.evaluate("OPENED.length") == n and bar.evaluate("openNow().join()") == "desk,desk")
    # ---- unplugged, and there again
    bar.evaluate("plug(['default','twin','usb']);1"); panel.evaluate("plug(['default','twin','usb']);1"); lost = "Saved microphone is unavailable. Check Audio input in Settings."
    check("unplugged: the bar says so", wait(bar, f"text[0]==={lost!r}"), bar.evaluate("text")); bar.wait_for_timeout(1500)
    check("  and no other microphone is opened for it", bar.evaluate("OPENED.length") == n and bar.evaluate("openNow().length") == 0 and bar.evaluate("pc===call_"), bar.evaluate("openNow()"))
    for f in (Path(ROOT) / "languages.toml", *sorted((Path(ROOT) / "languages").glob("*.toml"))):
        for code, words in tomllib.loads(f.read_text("utf-8")).items():
            if not isinstance(words, dict) or "bar" not in words: continue
            warning = words["bar"][lost]; say(t="tongue", lines={lost: warning})
            whole = wait(bar, "[$('line'),...$('line').children].every(e=>e.clientWidth>0&&e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1)", 1000)
            check(f"{code}: the live call shows the whole microphone warning", whole and "".join(bar.evaluate("$('line').innerText").split()) == "".join(warning.split()))
    say(t="tongue", lines={})
    bar.evaluate("say('');1"); check("  it says so again when something else had stood there", wait(bar, f"text[0]==={lost!r}"), bar.evaluate("text"))
    shown("desk"); check("Settings shows that it is missing, and offers no test", pick.evaluate("s=>s.selectedOptions[0].text") == "Saved microphone (unavailable)" and note.inner_text() == "Reconnect the microphone or choose another input." and test.is_disabled())
    bar.evaluate("plug(['default','desk','twin','usb']);1"); panel.evaluate("plug(['default','desk','twin','usb']);1")
    check("plugged in again: the call goes on with that one by itself", wait(bar, "openNow().join()==='desk,desk'&&rough?.c") and bar.evaluate("pc===call_&&text[0]") == "Listening", bar.evaluate("[openNow(),text]")); shown("desk"); check("  and it can be tested again", test.is_enabled() and note.is_hidden())
    # ---- picked, and it does not open
    bar.evaluate("window.GATE=new Promise(r=>window.release=r);1"); pick.select_option("usb")
    check("both streams stop before the replacement opens", wait(bar, "REQUESTS.at(-1)==='usb'&&!openNow().length"), bar.evaluate("openNow()"))
    bar.evaluate("window.WRONG='NotReadableError';release();GATE=null;1")
    check("the new input failed and the previous one stays closed", wait(bar, "tried>0&&!openNow().length"))
    bar.evaluate("window.WRONG='';roughly();1")
    check("a reply cannot reopen the previous mic", bar.evaluate("!rough"))
    check("a retry uses only the new mic", wait(bar, "openNow().join()==='usb,usb'", 9000), bar.evaluate("openNow()"))
    # ---- picked while the call is still opening
    bar.evaluate("hang();REQUESTS.length=0;window.GATE=new Promise(r=>window.release=r);call();1"); wait(bar, "REQUESTS.length"); pick.select_option("twin"); wait(bar, "inputId()==='twin'"); bar.evaluate("release();GATE=null;1")
    check("picked while the microphone opens: the last choice counts", wait(bar, "openNow().join()==='twin,twin'"), bar.evaluate("openNow()"))
    bar.evaluate("hang();REQUESTS.length=0;window.GATE=new Promise((r,no)=>window.rejectMic=()=>no(new DOMException('gone','NotFoundError')));call();1")
    wait(bar, "REQUESTS.length"); pick.select_option("desk"); wait(bar, "inputId()==='desk'"); bar.evaluate("rejectMic();GATE=null;1")
    check("a stale rejection retries the choice made while opening", wait(bar, "openNow().join()==='desk,desk'") and bar.evaluate("REQUESTS.join()") == "twin,desk,desk", bar.evaluate("REQUESTS"))
    bar.evaluate("hang();REQUESTS.length=0;window.GATE=new Promise(r=>window.release=r);window.pendingCall=call();1")
    wait(bar, "REQUESTS.length"); pick.select_option("twin"); wait(bar, "inputId()==='twin'"); bar.evaluate("hang();release();GATE=null;pendingCall")
    check("hanging up prevents retries after a selection change", bar.evaluate("REQUESTS.join()==='desk'&&!openNow().length&&!pc"))
    # ---- no call, dictation and the start phrase
    bar.evaluate("hang();plug(['default','desk','usb']);1"); n = bar.evaluate("OPENED.length"); say(t="toggle")
    check("a call without the saved microphone does not begin on another one", wait(bar, f"text[0]==={lost!r}&&!opening") and bar.evaluate("OPENED.length") == n and bar.evaluate("!pc&&!mic"), bar.evaluate("text"))
    check("  and its button opens Settings", bar.evaluate("$('main').textContent") == "Settings" and bar.evaluate("($('main').click(),OUT.at(-1))") == dict(t="panel", page="settings"), bar.evaluate("[$('main').textContent,OUT.at(-1)]"))
    say(t="wait", phrase="Hey Terp"); bar.wait_for_timeout(300); check("nor does waiting for the start phrase", bar.evaluate("OPENED.length") == n and bar.evaluate("!waiting"))
    bar.evaluate("plug(['default','desk','twin','usb']);1"); check("  until it is there again: then it waits by itself, and the bar says that", wait(bar, "waiting&&openNow().join()==='twin'&&text[0].includes('Hey Terp')"), bar.evaluate("[openNow(),text]"))
    bar.evaluate("plug(['default','desk','usb'],'desk');1"); check("unplugged while it waits: it stops and says why", wait(bar, f"!waiting&&!mic&&text[0]==={lost!r}") and bar.evaluate("openNow().length") == 0, bar.evaluate("[waiting,openNow(),text]"))
    pick.select_option(""); check("back to Windows default: it waits again at once", wait(bar, "waiting&&openNow().length===1&&openNow()[0]===''&&text[0].includes('Hey Terp')"), bar.evaluate("[openNow(),text]"))
    pick.select_option("usb"); check("the start phrase follows the choice too", wait(bar, "waiting&&openNow().join()==='usb'"), bar.evaluate("openNow()"))
    say(t="wait", phrase=""); wait(bar, "!mic"); bar.evaluate("take(true,{});1"); check("and so does dictation", wait(bar, "own&&mic&&openNow().join()==='usb'"), bar.evaluate("openNow()")); bar.evaluate("take(false,{});1")
    check("both exact and missing: the browser's own word for it is put the same way", bar.evaluate("deafWhy({name:'OverconstrainedError',message:'x'})") == lost)
    check("the chosen device is told to nobody", not any(x in str(p.evaluate("OUT")) for p in (panel, bar) for x in ("usb", "twin", "deviceId")), bar.evaluate("OUT"))
    check("nothing went wrong in the pages, and nothing was against their rules", not wrong and panel.evaluate("BAD.length") == 0 and bar.evaluate("BAD.length") == 0, (wrong, panel.evaluate("BAD"), bar.evaluate("BAD")))
    context.close()


if __name__ == "__main__":
    run(microphones)
