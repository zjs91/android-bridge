// 列出当前屏幕上的元素：node andui.js [过滤词]
const fs = require('fs');
const T = process.env.BRIDGE_TOKEN || (fs.existsSync(process.env.HOME + '/.bridge_token') ? fs.readFileSync(process.env.HOME + '/.bridge_token', 'utf8').trim() : '');
const B = process.env.BRIDGE_URL || 'http://192.168.1.7:8899';
(async () => {
  const q = process.argv[2] || '';
  const xml = await (await fetch(B + '/ui?t=' + T)).text();
  const re = /<node[^>]*>/g;
  let m, out = [];
  while ((m = re.exec(xml))) {
    const s = m[0];
    const g = k => { const x = new RegExp(k + '="([^"]*)"').exec(s); return x ? x[1] : ''; };
    const label = g('text') || g('content-desc');
    if (!label) continue;
    if (q && !label.toLowerCase().includes(q.toLowerCase())) continue;
    const bb = /\[(\d+),(\d+)\]\[(\d+),(\d+)\]/.exec(g('bounds'));
    if (!bb) continue;
    out.push(`${label} | ${Math.round((+bb[1] + +bb[3]) / 2)},${Math.round((+bb[2] + +bb[4]) / 2)} | ${g('class').split('.').pop()}`);
  }
  console.log(out.slice(0, 60).join('\n'));
})();
