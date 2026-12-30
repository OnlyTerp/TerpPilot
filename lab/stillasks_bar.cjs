// Run the selected build's actual hold handler. Only DOM, shell, clock and
// focus/animation endpoints are stand-ins; no card text comes from this rig.
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync('src/ui/capsule.html', 'utf8');
const start = html.indexOf("case'hold':");
const end = html.indexOf("case'dwell':", start);
if (start < 0 || end < 0) throw Error('Cannot locate capsule hold handler');
const helpers = html.split('\n').filter(line => /^(?:const cells=|function (?:boxed|head|quoted)\()/.test(line));
const noop = () => {};
const bar = vm.runInNewContext(`(() => {
    ${helpers.join('\n')}
    let holding, hand, next, asking, facts, whom, parts, of_, dwell, manual, big, lay, headline;
    const say = text => headline = text;
    const has = () => false, now = () => 0, host = {front: noop}, mouse = false, A = {};
    const withdrawType = noop, comes = noop, close = noop, waits_ = noop, aim = noop,
          mark = noop, rested = noop, more = noop, asksHim = noop;
    let elements;
    const $ = id => elements[id] ??= {
        firstChild: {}, textContent: '',
        replaceChildren(...nodes) { this.textContent = nodes.map(n => n.textContent ?? n).join(''); }
    };
    const document = {createElement: () => ({})};
    return m => {
        elements = {}; holding = false; headline = facts = '';
        switch (m.t) { ${html.slice(start, end)} }
        if (!holding || !headline) throw Error('Card did not reach the bar');
        return [headline, facts, $('item').textContent, $('yes').firstChild.nodeValue, $('no').firstChild.nodeValue];
    };
})()`, {noop});
process.stdout.write(JSON.stringify(JSON.parse(fs.readFileSync(0, 'utf8')).map(bar)));
