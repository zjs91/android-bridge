// 安卓控制小工具：node andc.js <cmd> [...args]
// cmd: ping | exec <shell> | shot <file> | tap <x> <y> | swipe <x1> <y1> <x2> <y2> [ms]
//      key <keyevent> | ui | find <文字> | input <ascii text>
const fs = require('fs');
const T = process.env.BRIDGE_TOKEN || (fs.existsSync(process.env.HOME + '/.bridge_token') ? fs.readFileSync(process.env.HOME + '/.bridge_token', 'utf8').trim() : '');
const B = process.env.BRIDGE_URL || 'http://192.168.1.7:8899';

const exec = async (cmd) => {
  const r = await fetch(B + '/?t=' + T + '&c=' + encodeURIComponent(cmd));
  const j = await r.json();
  return j;
};
const sleep = (ms) => new Promise(r => setTimeout(r, ms));

async function ui() {
  const r = await fetch(B + '/ui?t=' + T);
  const xml = await r.text();
  const nodes = [];
  const re = /<node[^>]*>/g;
  let m;
  while ((m = re.exec(xml))) {
    const s = m[0];
    const get = (k) => { const x = new RegExp(k + '="([^"]*)"').exec(s); return x ? x[1] : ''; };
    const b = get('bounds');
    const bb = /\[(\d+),(\d+)\]\[(\d+),(\d+)\]/.exec(b);
    if (!bb) continue;
    const text = get('text'), desc = get('content-desc'), rid = get('resource-id');
    if (!text && !desc && !rid) continue;
    nodes.push({ text, desc, rid, cls: get('class'),
      x1: +bb[1], y1: +bb[2], x2: +bb[3], y2: +bb[4] });
  }
  return nodes;
}

(async () => {
  const [cmd, ...a] = process.argv.slice(2);
  if (cmd === 'ping') return console.log((await fetch(B + '/ping')).status);
  if (cmd === 'exec') { const j = await exec(a.join(' ')); return console.log((j.out || '').trim() || (j.err || '').trim()); }
  if (cmd === 'shot') {
    const r = await fetch(B + '/shot?t=' + T);
    fs.writeFileSync(a[0] || 'and.png', Buffer.from(await r.arrayBuffer()));
    return console.log('saved', a[0], r.status);
  }
  if (cmd === 'tap') { await exec(`input tap ${a[0]} ${a[1]}`); return console.log('tap', a[0], a[1]); }
  if (cmd === 'swipe') { await exec(`input swipe ${a[0]} ${a[1]} ${a[2]} ${a[3]} ${a[4] || 300}`); return console.log('swipe'); }
  if (cmd === 'key') { await exec(`input keyevent ${a[0]}`); return console.log('key', a[0]); }
  if (cmd === 'input') { await exec(`input text '${a.join(' ')}'`); return console.log('input'); }
  if (cmd === 'ui') {
    const n = await ui();
    return console.log(JSON.stringify(n.slice(0, 80), null, 0));
  }
  if (cmd === 'find') {
    const q = a.join(' ');
    const n = await ui();
    const hit = n.filter(x => (x.text || '').includes(q) || (x.desc || '').includes(q));
    if (!hit.length) { console.log('没找到：' + q); return; }
    for (const h of hit) console.log(`${h.text || h.desc} | [${h.x1},${h.y1}][${h.x2},${h.y2}] | center ${Math.round((h.x1 + h.x2) / 2)},${Math.round((h.y1 + h.y2) / 2)}`);
    return;
  }
  console.log('用法: ping | exec | shot | tap | swipe | key | input | ui | find');
})();
