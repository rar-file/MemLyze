// Lays out a recording: which thread goes where, the words around it, and what you can do with it.
const D = JSON.parse(document.getElementById('recording').textContent);
const $ = q => document.querySelector(q), make = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const TABLE = [.800, .835, .840];  // the same colour as the page behind the picture
const RED = ['#a5291f', '#7d1626', '#b5402a'], CALM = ['#67537f', '#416285', '#c69038', '#62804f', '#2f6d66', '#8a5a3c', '#7a8592'], REST = '#8b8270';
const amount = n => { for (const [u, k] of [[1e9, 'GB'], [1e6, 'MB'], [1e3, 'KB']]) if (n >= u * .9995) { const v = n / u; return (v >= 99.95 ? v.toFixed(0) : v.toFixed(1)) + '\u00a0' + k; } return Math.round(n) + '\u00a0bytes'; };
const span = s => s < 1 ? Math.max(1, Math.round(s * 1000)) + ' ms' : s < 90 ? s.toFixed(1) + ' seconds' : s < 5400 ? Math.round(s / 60) + ' minutes' : (s / 3600).toFixed(1) + ' hours';
const SAY = {grew: 'only grew', stayed: 'filled up and stayed', went: 'came and went'};
const at = D.at, last = at.length - 1, T = at[last] || 1;
const look = t => { let a = 0, b = last; while (b - a > 1) { const m = (a + b) >> 1; at[m] <= t ? a = m : b = m; } return t - at[a] < at[b] - t ? a : b; };
const level = (v, t) => { let a = 0, b = last; while (b - a > 1) { const m = (a + b) >> 1; at[m] <= t ? a = m : b = m; } if (a == b) return v[a]; const f = Math.min(1, Math.max(0, (t - at[a]) / (at[b] - at[a] || 1))); return v[a] + (v[b] - v[a]) * f; };

// Lines that only grew come first. What does not fit is sewn together as "everything else".
const lines = [...D.lines].sort((a, b) => (b.kind == 'grew') - (a.kind == 'grew') || b.top - a.top);
const rows = lines.slice(0, 6).filter(l => l.top > Math.max(...D.held) * .015);
{ const other = D.held.map((h, i) => Math.max(0, h - rows.reduce((s, l) => s + l.bytes[i], 0))), top = Math.max(...other);
  if (top > Math.max(...D.held) * .02) rows.push({rest: true, code: 'Everything else', bytes: other, end: other[last], top}); }
let reds = 0, calm = 0; for (const r of rows) r.colour = r.rest ? REST : r.kind == 'grew' ? RED[reds++ % 3] : CALM[calm++ % CALM.length];
const where = l => l.rest ? 'Python itself, libraries and smaller lines' : 'line ' + l.line + (new Set(D.lines.map(x => x.file)).size > 1 ? ' of ' + l.file : '');

const sheet = $('#sheet'), canvas = $('#cloth'), still = matchMedia('(prefers-reduced-motion: reduce)');
let cloth = null, flat = null, G = null, run = 0, playing = false;
try { cloth = Cloth(canvas); } catch (e) { console.warn('Memlyze: drawing without WebGL.', e); }

function plan() {
  const W = document.documentElement.clientWidth, phone = W < 760;
  const x0 = phone ? 18 : Math.round(Math.min(72, W * .05)), edge = Math.round(phone ? W * .8 : W - Math.min(420, W * .246)), x1 = edge - 10;
  const lane = phone ? 2.1 : 3.05, tops = rows.map(l => l.top), room = phone ? 125 : 165;
  let unit = 1; const all = u => tops.reduce((s, t) => s + Math.max(1, Math.round(t / u)), 0);
  for (let e = 1; all(unit) > room; e *= 10) for (const k of [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8]) if (all(unit = k * e) <= room) break;
  return {W, phone, x0, edge, x1, lane, unit, x: t => x0 + t / T * (x1 - x0), t: x => Math.min(T, Math.max(0, (x - x0) / (x1 - x0) * T))};
}

// The program's name in satin stitch: short threads laid across the letters at one angle.
function letters(s, p, text, x, y, width, most) {
  const m = document.createElement('canvas'), g = m.getContext('2d', {willReadFrequently: true}), Q = 2, face = z => `${z}px Sewn, system-ui, sans-serif`;
  g.font = face(100); const size = Math.min(most, width / (g.measureText(text).width / 100 || 1)); if (size < 20) return size;
  m.width = Math.ceil(width + 40) * Q; m.height = Math.ceil(size * 1.5) * Q; g.scale(Q, Q); g.font = face(size); g.fillText(text, 10, size * 1.05);
  const d = g.getImageData(0, 0, m.width, m.height).data, on = (a, b) => { a = Math.round(a * Q); b = Math.round(b * Q); return a >= 0 && b >= 0 && a < m.width && b < m.height && d[(b * m.width + a) * 4 + 3] > 127; };
  const w = m.width / Q, h = m.height / Q, an = -.56, cx = Math.cos(an), cy = Math.sin(an), thin = Math.min(1.3, Math.max(.8, size / 118)), gap = thin * 1.42, C = rgb('#23405f'), step = gap / Math.abs(cy);
  for (let o = -h / Math.abs(cy) * cx - 10; o < w + 10; o += step) {
    let from = null; const f = .90 + s.rnd() * .2;
    for (let q = 0; q <= h / -cy; q += .6) {
      const X = o + q * cx, Y = h + q * cy, v = on(X, Y);
      if (v && !from) from = [X, Y];
      if (!v && from) {
        const long = Math.hypot(X - from[0], Y - from[1]); if (long > 2.5) {
          const parts = Math.max(1, Math.round(long / 46)), cut = [0]; for (let i = 1; i < parts; i++) cut.push((i + (s.rnd() - .5) * .55) / parts); cut.push(1);
          for (let c = 0; c < parts; c++) { const L = long * (cut[c + 1] - cut[c]), n = Math.max(3, Math.ceil(L / 5)), pts = [];
            for (let i = 0; i <= n; i++) { const k = i / n, a = cut[c] + (cut[c + 1] - cut[c]) * k; pts.push([x - 10 + from[0] + (X - from[0]) * a, y + from[1] + (Y - from[1]) * a, 4.9 + Math.min(3.4, L * .085) * Math.pow(Math.sin(k * Math.PI), .7), -1, Math.min(.999, Math.max(.001, k))]); }
            s.strip(pts, thin, C.map(v => v * f), {kind: 2}); } }
        from = null; } } }
  return size;
}
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255);

// One thread for every `unit` bytes, from the moment they were taken to the moment they were let go.
// A recording says how much a line let go of, not which piece. Lines that keep refilling are drawn oldest out first.
function threads(l, unit) {
  const live = [], all = [], lanes = [], oldest = l.kind == 'went' && l.end > 0, steps = 1600;
  for (let i = 0; i <= steps; i++) {
    const u = i / steps, v = level(l.bytes, u * T) / unit, want = l.top < unit ? +(v > l.top / unit * .3) : Math.abs(v - live.length) > .7 ? Math.round(v) : live.length;
    while (live.length < want) { let k = lanes.indexOf(0); if (k < 0) { k = lanes.length; lanes.push(0); } lanes[k] = 1; const t = {lane: k, from: u, to: null}; live.push(t); all.push(t); }
    while (live.length > want) { const t = oldest ? live.shift() : live.pop(); t.to = u; lanes[t.lane] = 0; }
  }
  return {all, n: Math.max(1, lanes.length)};
}
const R = new Float32Array(4096); { let s = 12345; for (let i = 0; i < 4096; i++) { s = (s * 1103515245 + 12345) & 0x7fffffff; R[i] = s / 0x7fffffff; } }
const noise = (x, k) => { const i = Math.floor(x), f = x - i, a = f * f * (3 - 2 * f), g = j => R[(j * 7 + k * 131) & 4095]; return g(i) * (1 - a) + g(i + 1) * a; };

function sew() {
  const p = plan(), s = Sewing(), rnd = s.rnd; G = p;
  let y = p.phone ? 18 : 34; const size = letters(s, p, D.program, p.x0, y, p.x1 - p.x0 - (p.phone ? 6 : 60), p.phone ? 74 : 136);
  $('#name').classList.toggle('plain', size < 20); y += Math.max(30, size * 1.32) + (p.phone ? 8 : 6);
  const words = $('#words'); words.style.left = p.x0 + 'px'; words.style.width = Math.min(p.x1 - p.x0, 760) + 'px'; words.style.top = y + 'px'; y += words.offsetHeight + (p.phone ? 20 : 28);
  const jobs = [], linen = [.86, .81, .72], far = p.W - p.edge, end = p.edge - 14, when = x => Math.min(.999, Math.max(.001, (x - p.x0) / (p.x1 - p.x0)));
  rows.forEach((l, k) => {
    const tag = l.tag; tag.style.left = p.x0 + 'px'; tag.style.top = y + 'px'; tag.style.width = p.x1 - p.x0 + 'px'; const above = tag.firstChild.offsetHeight + (p.phone ? 7 : 9), {all, n} = threads(l, p.unit);
    l.y0 = y; l.y1 = y + above + n * p.lane; tag.style.height = l.y1 - y + 8 + 'px'; jobs.push([l, k, y + above, n, all]); y = l.y1 + (p.phone ? 20 : 22); });
  const axis = $('#axis'); axis.style.top = y - 6 + 'px'; axis.replaceChildren(); const fit = p.phone ? 4 : 8, tick = T < 90 ? [1e-3, 1e-2, .1, 1, 10].flatMap(e => [e, 2 * e, 5 * e]).find(k => T / k <= fit) : [15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200, 14400, 28800, 86400].find(k => T / k <= fit) || Math.ceil(T / fit / 86400) * 86400;
  for (let t = 0; t <= T * 1.0001; t += tick) { const b = make('i', '', t == 0 ? 'start' : T >= 90 ? (tick >= 3600 ? t / 3600 + ' h' : +(t / 60).toFixed(2) + ' min') : +t.toFixed(3) + ' s'); b.style.left = p.x(t) + 'px'; if (p.x(t) < p.x1 - 26) axis.append(b); }
  for (const [t, name] of D.marks) if (t <= T) { const b = make('b', '', name); b.style.left = p.x(t) + 'px'; axis.append(b); }
  const low = y + (D.marks.length ? 70 : 42), H = Math.round(low + 46); G.H = H; G.low = low; sheet.style.height = H + 'px';

  // the cloth's own yarn, frayed along both cut edges
  const fray = (x, y, A) => { const l = 2 + rnd() * rnd() * (rnd() < .16 ? 34 : 11), q = []; A += (rnd() - .5) * .6; for (let i = 0; i <= 6; i++) { q.push([x, y, 3.6 - i * .3, -1]); x += Math.cos(A) * (l + 5) / 6; y += Math.sin(A) * (l + 5) / 6; A += (rnd() - .46) * .5; } s.strip(q, 1.05, linen.map(v => v * (.92 + rnd() * .12))); };
  for (let q = 1; q < low; q += 2.9) fray(p.edge - 5, q, 0); for (let q = 1; q < p.edge; q += 2.9) fray(q, low - 5, Math.PI / 2);
  for (const [l, k, top, n, all] of jobs.reverse()) for (const h of all) {
    const Y = top + (h.lane + .5) * p.lane, a = p.x0 + h.from * (p.x1 - p.x0) + rnd() * 2, b = h.to == null ? null : p.x0 + h.to * (p.x1 - p.x0) - 1.5 + rnd() * 2; if (b != null && b - a < 3) continue;
    const big = l.kind == 'grew', lum = .88 + rnd() * .24, c = rgb(l.colour).map(v => Math.min(1, v * lum)), w = Math.floor(rnd() * 50), r = p.lane * .498 * (.94 + rnd() * .12), z = 4.2 + r + rnd() * 1.2, pts = [];
    const wave = x => (noise(x * .012 + w, h.lane * 3 + k) - .5) * .62 * p.lane * Math.min(1, (x - a) / 40);
    for (let x = a; x < (b ?? end); x += 9) pts.push([x, Y + wave(x), z + (noise(x * .03 + w, 40 + h.lane) - .5) * 1.3, when(x)]);
    if (b != null) pts.push([b, Y, z, when(b)]);
    else { // never let go: over the edge and down
      const up = h.lane / n, reach = p.phone ? .42 : Math.min(1.5, Math.max(.6, far / 354)), long = ((big ? 270 : 120) + rnd() * (big ? 400 : 150)) * (p.phone ? .8 : reach), d = p.phone ? 4 : 5, m = Math.round(long / d), stop = H - 8 - rnd() * 60, z1 = 2.6 + rnd() * (big ? 13 : 7);
      const goal = (big ? 1.16 : .86) + (p.phone ? .24 : 0) + (rnd() - .5) * (big ? .62 : .8) - (1 - up) * (big ? .26 : .1), bend = (big ? .0085 : .012) * (.75 + rnd() * .6) / reach, tail = (rnd() - .5) * .01; let x = end, q = Y + wave(end), A = 0;
      for (let j = 0; j <= m && q < stop; j++) { const t = j / m, gone = x - p.edge; pts.push([x, q, gone < 3 ? z : Math.max(2.2, z + (z1 - z) * Math.min(1, (gone - 3) / 70) - (t > .7 ? (t - .7) * 3 * Math.min(6, z1 - 2.4) : 0)), 1 + t]); x += Math.cos(A) * d; q += Math.sin(A) * d; if (x > p.edge - 4) A += (goal - A) * bend * d * Math.min(1, (x - p.edge + 4) / (p.phone ? 16 : 50)) + tail * d * Math.max(0, t - .45); }
      const e = pts[pts.length - 1], f = pts[Math.max(0, pts.length - 3)]; for (let j = 0; j < 4; j++) s.fuzz(e[0], e[1], e[2] - .6, e[3], r * 1.1, c, Math.atan2(e[1] - f[1], e[0] - f[0]) + (rnd() - .5) * .4);
    }
    s.strip(pts, r, c);
  }
  const dpr = Math.min(3, devicePixelRatio || 1); canvas.style.height = H + 'px';
  if (cloth) { cloth.size(p.W, H, dpr, Math.min(3, Math.max(2, dpr)), [p.edge, low], TABLE); cloth.load(new Float32Array(s.out)); } else flat = s.plain;
}

// Without WebGL: the same stitches as plain strokes.
function drawFlat() {
  const dpr = devicePixelRatio || 1; canvas.width = G.W * dpr; canvas.height = G.H * dpr; const g = canvas.getContext('2d'); if (!g) return; g.scale(dpr, dpr);
  g.fillStyle = `rgb(${TABLE.map(v => v * 255)})`; g.fillRect(0, 0, G.W, G.H); g.fillStyle = '#e4dfd3'; g.fillRect(0, 0, G.edge, G.low); g.lineCap = 'round';
  for (const [pts, r, c] of flat) { g.strokeStyle = `rgb(${c.map(v => Math.round(v * 235))})`; g.lineWidth = r * 1.7; g.beginPath(); pts.forEach((q, i) => i ? g.lineTo(q[0], q[1]) : g.moveTo(q[0], q[1])); g.stroke(); }
}

const show = i => { for (const l of rows) { const v = l.bytes[i]; l.num.textContent = i == last ? (l.end ? amount(l.end) + ' at the end' : `${amount(l.top)}, all let go`) : amount(v); } $('#total').textContent = i == last ? '' : `${at[i].toFixed(T < 10 ? 2 : 1)} s: ${amount(D.held[i])} in all`; };

function play() {
  const me = ++run; playing = false; if (!cloth) { drawFlat(); show(last); return; }
  if (still.matches || last < 3) { cloth.draw(9, 0); show(last); return; }
  const SEW = 2600, OUT = 1500; let t0 = null, before = 0, prev = 0, slow = 0; playing = true; const c0 = performance.now(); cloth.draw(0, 0); show(0); cloth.settle();
  if (performance.now() - c0 > 700) { stop(); show(last); return; }  // no graphics card worth the name: show it finished
  const frame = t => { if (me != run) return; t0 ??= t; const e = t - t0; if (prev && t - prev > 60 && ++slow > 4) { stop(); show(last); return; } prev = t;
    if (e < SEW) { const k = e / SEW; cloth.draw(k, 0, G.x(before * T) - 64, G.x(k * T) + 60); before = k; show(Math.min(last - 1, look(k * T))); }
    else if (e < SEW + OUT) { const k = (e - SEW) / OUT; if (before < 1) { cloth.draw(1, 0, G.x(before * T) - 64, G.W); before = 1; show(last); } const q = 1 - Math.pow(1 - k, 3); cloth.draw(1 + q * 1.001, Math.sin(k * 13) * Math.pow(1 - k, 2) * .8, G.x1 - 30, G.W); }
    else { playing = false; cloth.draw(9, 0, G.x1 - 60, G.W); return; }
    requestAnimationFrame(frame); };
  requestAnimationFrame(frame);
}

const stop = () => { run++; playing = false; if (cloth) cloth.draw(9, 0); };  // jump to the end

function pick(l) {
  for (const r of rows) r.tag.setAttribute('aria-pressed', r === l); for (const r of document.querySelectorAll('#all tbody tr')) r.classList.toggle('on', r.line === l);
  const c = $('#code'); c.replaceChildren(); $('#below').style.setProperty('--c', l.colour || CALM[6]);
  $('#who').textContent = l.rest ? 'Everything else' : `${l.file}, line ${l.line}`;
  $('#did').textContent = l.rest ? 'Python itself, the libraries you use, and lines too small to sew.' : {grew: `It only grew, from start to end. It was still holding ${amount(l.end)} when the program ended.`, stayed: `It filled up to ${amount(l.top)} once and stayed there.`, went: `It held ${amount(l.top)} at most and ${l.end ? 'let go of some of it: ' + amount(l.end) + ' was left at the end' : 'let go of all of it'}.`}[l.kind] + (l.pieces?.[last] > 1 ? ` That is ${l.pieces[last].toLocaleString('en')} pieces.` : '');
  const text = l.rest ? [] : l.around; for (let i = 0; i < 11; i++) { const n = l.first + i, row = make('div', !l.rest && n == l.line ? 'here' : ''); row.append(make('i', '', text[i] != null && (text[i] || i < text.length - 1) ? n : ''), make('span', '', text[i] || ' ')); c.append(row); }
}

{ // words
  const grew = rows.filter(l => l.kind == 'grew'), many = new Set(D.lines.map(x => x.file)).size > 1, name = l => `ine ${l.line}` + (many ? ` of ${l.file.split('/').pop()}` : '');
  document.title = D.program + ' in thread'; $('#name').textContent = D.program;
  $('#first').textContent = !D.lines.length ? 'No line of your code held enough memory to show.' : grew.length == 1 ? `L${name(grew[0])} only ever grew. It was still holding ${amount(grew[0].end)} at the end.` : grew.length > 1 ? `${grew.length} lines only ever grew. Look at l${name(grew[0])} first, it held ${amount(grew[0].end)} at the end.` : 'No line kept growing.';
  $('#then').textContent = `${{finished: 'The run took', stopped: 'It was stopped after', crashed: 'It crashed after'}[D.ended] || 'The run took'} ${span(D.seconds)} and held ${amount(Math.max(...D.most))} at most.`;
  for (const l of rows) { const b = make('button', 'row'), h = make('span', 'label'); b.type = 'button'; const code = make(l.rest ? 'strong' : 'code', '', l.code || '(no source)'); l.num = make('em'); h.append(code, make('span', 'at', where(l)), l.num); b.append(h); l.tag = b; b.onclick = () => pick(l); $('#rows').append(b); }
  const body = $('#all tbody'); for (const l of lines) { const tr = make('tr'), c = make('td'), b = make('button', '', `${l.file}:${l.line}`); tr.line = l; b.type = 'button'; b.onclick = () => { pick(l); $('#label').scrollIntoView({block: 'nearest', behavior: still.matches ? 'auto' : 'smooth'}); }; c.append(b); tr.append(c, make('td', 'src', l.code), make('td', l.kind, SAY[l.kind]), make('td', 'n', amount(l.top)), make('td', 'n', amount(l.end))); body.append(tr); }
  if (!lines.length) $('#below').hidden = true;
}

let width = 0; const lay = () => { const W = document.documentElement.clientWidth; if (W == width) return false; width = W; sew(); $('#unit').textContent = `One thread is ${amount(G.unit)}.`; return true; };
document.fonts.load('100px Sewn', D.program).catch(() => {}).then(() => document.fonts.ready).then(() => {
  lay(); if (rows.length) pick(rows[0]); play(); document.body.dataset.ready = 1;
  let wait; addEventListener('resize', () => { clearTimeout(wait); wait = setTimeout(() => { if (lay()) { cloth ? stop() : drawFlat(); show(last); } }, 120); });
  canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); run++; playing = false; }); canvas.addEventListener('webglcontextrestored', () => { cloth = Cloth(canvas); width = 0; lay(); cloth.draw(9, 0); show(last); });
});
$('#again').onclick = () => play();
{ const line = $('#line'), move = e => { const box = sheet.getBoundingClientRect(), x = e.clientX - box.left, y = e.clientY - box.top; if (!G || !rows.length || x < G.x0 - 6 || x > G.x1 + 6 || y < rows[0].y0 - 10 || y > G.low) return leave(); if (playing) stop(); const t = G.t(x); line.hidden = false; line.style.cssText = `left:${G.x(t)}px;top:${rows[0].y0}px;height:${rows[rows.length - 1].y1 - rows[0].y0 + 8}px`; show(look(t)); };
  const leave = () => { if (line.hidden) return; line.hidden = true; show(last); }; sheet.addEventListener('pointermove', move); sheet.addEventListener('pointerleave', leave); }
