import { $, clamp, clock, number, tone, isPoint } from './model.js';

const sans = 'Manrope, sans-serif';
const mono = '"DM Mono",monospace';
const amber = '#ffbd65';
const isStage = () => document.body.classList.contains('presenting') && innerWidth > 900;

function surface(el) {
  const w = el.clientWidth,
    h = el.clientHeight;
  const ratio = Math.min(2.5, window.devicePixelRatio || 1);
  const W = Math.round(w * ratio),
    H = Math.round(h * ratio);
  if (el.width !== W || el.height !== H) {
    el.width = W;
    el.height = H;
  }
  const g = el.getContext('2d');
  g.setTransform(ratio, 0, 0, ratio, 0, 0);
  g.clearRect(0, 0, w, h);
  return { g, w, h };
}

function rule(g, x, y, u, v, color, width = 1) {
  g.beginPath();
  g.moveTo(x, y);
  g.lineTo(u, v);
  g.strokeStyle = color;
  g.lineWidth = width;
  g.stroke();
}

function text(g, s, x, y, color, font, align = 'center') {
  g.fillStyle = color;
  g.font = font;
  g.textAlign = align;
  g.textBaseline = 'middle';
  g.fillText(s, x, y);
}

function disc(g, x, y, r, fill, stroke = null, line = 1) {
  g.beginPath();
  g.arc(x, y, r, 0, 2 * Math.PI);
  if (fill) {
    g.fillStyle = fill;
    g.fill();
  }
  if (stroke) {
    g.lineWidth = line;
    g.strokeStyle = stroke;
    g.stroke();
  }
}

function quantile(values, p) {
  if (!values.length) return 0;
  values.sort((a, b) => a - b);
  return values[Math.floor(p * (values.length - 1))];
}

function nice(v) {
  if (v <= 0) return 1;
  const f = 10 ** Math.floor(Math.log10(v));
  return (Math.ceil((v / f) * 2) * f) / 2;
}

function short(s, n) {
  return s.length <= n ? s : s.slice(0, n - 1) + '…';
}

function layout(state, w, h) {
  const narrow = w < 550,
    stage = isStage();
  const rowFont = stage ? clamp(innerWidth * 0.0124, 14, 24) : w < 550 ? 11 : w < 880 ? 12 : w > 1150 ? 16 : 14;
  const maxName = Math.max(...state.chosen.map((i) => state.scan.channels[i].label.length));
  const chars = clamp(maxName, 3, narrow ? 6 : 11);
  const l = Math.round((narrow ? 20 : stage ? 47 : 42) + rowFont * 0.61 * chars);
  const r = w - (stage ? Math.max(117, rowFont * 6.35) : narrow ? 53 : w < 850 ? 93 : 109);
  const top = stage ? 49 : 41,
    bottom = h - (stage ? 45 : 34),
    height = bottom - top;
  const pitch = height / state.chosen.length;
  return {
    w,
    h,
    l,
    r,
    top,
    bottom,
    height,
    pitch,
    chars,
    narrow,
    stage,
    span: r - l,
    x: (t) => l + ((t - state.start) / state.width) * (r - l),
  };
}

function marks(state, g, L) {
  const { l, top, bottom, height, x, stage, narrow } = L;
  const w = state.width,
    t0 = state.start,
    t1 = t0 + w;
  // Allocate additional lanes only where annotated intervals actually overlap.
  const lanes = [],
    visible = [];
  const events = state.scan.events.filter((e) => e.t < t1 && (isPoint(e) ? e.t >= t0 : e.end > t0));
  for (const e of events) {
    let lane = 0;
    while (lane < 2 && lanes[lane] > e.t + 1e-7) lane++;
    lanes[lane] = e.end;
    visible.push({ e, lane });
  }
  const yPitch = (top - 8) / Math.max(1, lanes.length);
  g.save();
  g.beginPath();
  g.rect(l, 0, L.span, bottom);
  g.clip();
  for (const [idx, { e, lane }] of visible.entries()) {
    const a = x(Math.max(t0, e.t)),
      b = x(Math.min(t1, e.end));
    const fill = e.color;
    const y = 5 + lane * yPitch;
    if (isPoint(e)) {
      const size = clamp(yPitch * 0.23, 3, 6);
      g.save();
      g.translate(a, y + yPitch / 2);
      g.rotate(Math.PI / 4);
      g.fillStyle = fill;
      g.fillRect(-size, -size, 2 * size, 2 * size);
      g.restore();
      const next = visible[idx + 1]?.e;
      const room = (next ? x(next.t) : L.r) - a;
      const font = '700 ' + (stage ? 16 : narrow ? 10 : 12) + 'px ' + sans;
      g.font = font;
      if (room > g.measureText(e.name).width + 24 && yPitch > 15)
        text(g, e.name, a + 12, y + yPitch / 2, fill, font, 'left');
    } else {
      const width = Math.max(1, b - a - 2);
      g.fillStyle = fill + '1c';
      g.beginPath();
      g.roundRect(a + 1, y, width, yPitch - 2, Math.min(5, width / 2));
      g.fill();
      g.fillStyle = fill + (e.label === 'rest' ? '03' : '06');
      g.fillRect(a, top, b - a, height);
      if (width > 20 && yPitch >= 13) {
        const f = stage ? clamp(innerWidth * 0.011, 15, 21) : narrow ? 10 : 13;
        const font = '700 ' + Math.min(yPitch - 3, f) + 'px ' + sans;
        g.font = font;
        if (g.measureText(e.name).width + 11 < width)
          text(g, e.name, (a + b) / 2, y + yPitch / 2 - 1, fill, font);
      }
    }
    if (e.t >= t0) {
      g.setLineDash([3, 5]);
      rule(g, a, top, a, bottom, fill + '70');
      g.setLineDash([]);
    }
  }
  if (!events.length) {
    text(g, 'No markers in this window', l + 3, top / 2, '#92a5bf', '500 12px ' + sans, 'left');
  }
  g.restore();
}

function grid(state, g, L) {
  const { l, r, top, bottom, h, pitch, span, stage, narrow, x } = L;
  const seconds = state.width,
    start = state.start;
  const axisStep =
    [0.1, 0.2, 0.25, 0.5, 1, 2, 4, 5, 8, 10].find(
      (v) => v >= (seconds * (stage ? 100 : narrow ? 58 : 72)) / span,
    ) || 10;
  const step = axisStep / 4;
  for (let k = Math.ceil(start / step - 1e-6); k * step <= start + seconds + 0.00001; k++) {
    const t = k * step,
      u = Math.round(x(t)) + 0.5;
    const major = k % 4 === 0;
    rule(g, u, top, u, bottom, major ? '#29394b' : '#192639');
    if (major) {
      const stamp = clock(t, axisStep < 0.5 ? 2 : axisStep < 1 ? 1 : 0);
      const tick = document.createElement('span');
      tick.className = 'tick';
      tick.textContent = stamp;
      tick.style.left = u + 'px';
      tick.style.top = bottom + (h - bottom) / 2 + 'px';
      $('traceLabels').append(tick);
      state.ticks.push({ tick, u, chars: stamp.length });
    }
  }
  for (let j = 0; j < state.chosen.length; j++) {
    const y = top + pitch * (j + 0.5);
    rule(g, l, y, r, y, '#26354a');
  }
  rule(g, l, top, l, bottom, '#2e4055');
  rule(g, r, top, r, bottom, '#2e4055');
}

function series(state) {
  const gainGroups = new Map();
  const list = state.chosen.map((i, j) => {
    const ch = state.scan.channels[i];
    const group = ch.kind + '/' + (ch.unit || 'native');
    const rows = state.signals.rows(i, state.start, state.start + state.width);
    const values = [];
    for (const row of rows) for (const v of row.samples) if (Number.isFinite(v)) values.push(v);
    const center = quantile(values, 0.5);
    // Auto scale includes every finite peak. A deliberate increase in gain
    // can clip the viewport, which is then flagged on each affected row.
    const peak = values.length ? Math.max(center - values[0], values.at(-1) - center) : 0;
    if (!gainGroups.has(group)) gainGroups.set(group, []);
    if (peak > 0) gainGroups.get(group).push(peak);
    return { ch, rows, i, j, center, group, color: tone(j, state.chosen.length) };
  });
  for (const line of list) {
    const peak = Math.max(0, ...gainGroups.get(line.group));
    line.range = nice(peak * 1.02) / state.gain;
  }
  return list;
}

function path(g, line, L, start, width) {
  const { l, r, top, pitch } = L;
  const base = top + pitch * (line.j + 0.5);
  const y = (v) => base - ((v - line.center) * pitch * 0.465) / line.range;
  const pps = L.span / width;
  const scale = pps / line.ch.hz;
  g.save();
  g.beginPath();
  g.rect(l, base - pitch * 0.49, L.span, pitch * 0.98);
  g.clip();
  g.strokeStyle = line.color;
  g.lineWidth = L.stage ? 1.85 : L.span > 960 ? 1.55 : L.narrow ? 1 : 1.32;
  g.lineJoin = 'round';
  g.lineCap = 'round';
  g.beginPath();
  let pen = false,
    low = Infinity,
    high = -Infinity,
    lastX = 0,
    first = 0,
    last = 0;
  let lowPos = 0,
    highPos = 0,
    clipped = 0;
  function point(a, b) {
    if (!pen) {
      g.moveTo(a, b);
      pen = true;
    } else g.lineTo(a, b);
  }
  function flush() {
    if (low === Infinity) return;
    point(lastX, y(first));
    if (low !== high) {
      point(lastX, y(lowPos < highPos ? low : high));
      point(lastX, y(lowPos < highPos ? high : low));
      point(lastX, y(last));
    }
    low = Infinity;
    high = -Infinity;
  }
  // A pixel column keeps both signed extrema in their original time order.
  // NaNs break the path rather than turning missing samples into a flat line.
  for (const row of line.rows) {
    for (let j = 0; j < row.samples.length; j++) {
      const value = row.samples[j],
        sample = row.first + j;
      const px = l + (sample / line.ch.hz - start) * pps;
      if (!Number.isFinite(value)) {
        flush();
        pen = false;
        continue;
      }
      if (Math.abs(value - line.center) > line.range * 1.05) clipped++;
      if (scale >= 0.7) point(px, y(value));
      else {
        const col = Math.floor(px) + 0.5;
        if (col !== lastX) flush();
        lastX = col;
        if (low === Infinity) first = value;
        if (value < low) {
          low = value;
          lowPos = sample;
        }
        if (value > high) {
          high = value;
          highPos = sample;
        }
        last = value;
      }
    }
  }
  flush();
  g.stroke();
  if (scale > 6) {
    for (const row of line.rows)
      row.samples.forEach((v, k) => {
        if (Number.isFinite(v)) disc(g, l + ((k + row.first) / line.ch.hz - start) * pps, y(v), 2.5, line.color);
      });
  }
  g.restore();
  if (clipped) {
    g.fillStyle = line.color;
    g.fillRect(r - 3, base - pitch * 0.4, 3, 4);
  }
  line.clipped = clipped;
}

export function traces(state) {
  const { g, w, h } = surface($('traces'));
  const L = layout(state, w, h);
  state.layout = L;
  const list = series(state);
  const scales = new Set(list.map((l) => '±' + Number(l.range.toPrecision(4)) + ' ' + (l.ch.unit || 'a.u.')));
  $('rowScale').textContent = scales.size === 1 ? [...scales][0] : '';
  $('rowScale').title = 'Half-range above and below each channel’s window median';
  const box = $('traceLabels');
  box.replaceChildren();
  state.ticks = [];
  marks(state, g, L);
  grid(state, g, L);
  state.series = list;
  for (const line of list) {
    path(g, line, L, state.start, state.width);
    const label = document.createElement('span'),
      reading = document.createElement('span');
    label.className = 'tag';
    reading.className = 'reading';
    label.textContent = short(line.ch.label, L.chars);
    const value = document.createElement('span'),
      unit = document.createElement('span');
    unit.textContent = line.ch.unit || 'a.u.';
    unit.className = 'unit';
    reading.append(value, unit);
    const y = L.top + L.pitch * (line.j + 0.5) + 'px';
    for (const el of [label, reading]) {
      el.style.top = y;
      el.style.color = line.color;
      box.append(el);
    }
    line.output = value;
  }
  const marker = $('cursor');
  marker.style.top = L.top + 'px';
  marker.style.bottom = h - L.bottom + 'px';
  marker.hidden = false;
  $('traceDescription').textContent =
    list.map((l) => l.ch.label).join(', ') +
    '. ' +
    clock(state.start, 3) +
    ' to ' +
    clock(state.start + state.width, 3) +
    '.';
  prepareMap(state);
}

export function updateCursor(state) {
  const { layout: L, t } = state;
  const xx = L.x(t);
  const marker = $('cursor');
  marker.style.left = xx + 'px';
  const stamp = marker.firstElementChild;
  stamp.textContent = clock(t, 3);
  const char = L.stage ? clamp(innerWidth * 0.0096, 14, 18) * 0.61 : L.narrow ? 6.2 : 7.4;
  const half = stamp.textContent.length * char * 0.5 + 9;
  const labelX = clamp(xx, half + 2, L.w - half - 2);
  stamp.style.left = labelX - xx + 'px';
  for (const { tick, u, chars } of state.ticks)
    tick.hidden = Math.abs(labelX - u) < half + chars * char * 0.5 + 6;
  for (const line of state.series) {
    line.output.textContent = number(state.signals.value(line.i, t), L.narrow);
  }
  $('jump').textContent = clock(t, 3);
  $('seek').value = t;
  $('seek').setAttribute('aria-valuetext', clock(t, 3));
  drawMap(state);
  overview(state);
}

export function hover(state, ev) {
  const rect = $('traces').getBoundingClientRect();
  const L = state.layout;
  const u = clamp(ev.clientX - rect.left, L.l, L.r),
    v = ev.clientY - rect.top;
  const t = Math.min(state.scan.seconds - 1e-6, state.start + ((u - L.l) / L.span) * state.width);
  const i = Math.floor((v - L.top) / L.pitch);
  const line = state.series[i];
  const tip = $('hover');
  if (line) {
    const val = number(state.signals.value(line.i, t));
    tip.textContent = clock(t, 3) + '  ·  ' + line.ch.label + '   ' + val + ' ' + (line.ch.unit || 'a.u.');
  } else {
    let event = null,
      dist = Infinity;
    for (const e of state.scan.events) {
      const d = Math.abs(e.t - t);
      if ((d < (6 * state.width) / L.span || (e.t <= t && t < e.end)) && d < dist) {
        event = e;
        dist = d;
      }
    }
    tip.textContent = event ? event.name + '   ' + clock(event.t, 3) : clock(t, 3);
  }
  tip.hidden = false;
  tip.style.left = clamp(u + 12, 6, L.w - tip.offsetWidth - 6) + 'px';
  tip.style.top = clamp(v - 38, 4, L.h - 36) + 'px';
  return t;
}

function overview(state) {
  const { g, w, h } = surface($('overview'));
  const x = (t) => 7 + ((w - 14) * t) / state.scan.seconds;
  const mid = h / 2;
  g.fillStyle = '#28384d';
  g.beginPath();
  g.roundRect(7, mid - 7, w - 14, 14, 4);
  g.fill();
  for (const e of state.scan.events) {
    if (e.t >= state.scan.seconds) continue;
    const a = x(e.t),
      b = x(Math.min(e.end, state.scan.seconds));
    g.fillStyle = e.color + (isPoint(e) ? 'bc' : '99');
    g.fillRect(a, mid - 7, Math.max(1, b - a - 1), 14);
  }
  const begin = x(state.start),
    end = x(state.start + state.width);
  g.strokeStyle = '#c7d5e9';
  g.fillStyle = '#dce8ff20';
  g.lineWidth = 1;
  g.beginPath();
  g.roundRect(begin, mid - 12, Math.max(2, end - begin), 24, 3);
  g.fill();
  g.stroke();
  const pos = x(state.t);
  rule(g, pos, mid - 13, pos, mid + 13, amber, 2);
  disc(g, pos, mid, 5, amber, '#392b1e', 1.5);
}

// A scalp diagram uses the template only when a channel names a single
// identifiable EEG electrode. Never assign ECoG, bipolar or MEG data to it.
function sensors(state) {
  if (state.scan.ref === 'bipolar' || !state.positions) return [];
  const points = [],
    seen = new Set();
  state.scan.channels.forEach((ch, i) => {
    const name = ch.name.toUpperCase();
    const xy = state.positions[name];
    if (ch.kind !== 'EEG' || ch.unit !== 'µV' || !Array.isArray(xy) || seen.has(name)) return;
    if (Math.hypot(...xy) > 0.99) return;
    seen.add(name);
    points.push({ x: xy[0], y: xy[1], i, name: ch.name });
  });
  return points.length >= 12 ? points : [];
}

const ramp = [
  [53, 70, 185],
  [38, 124, 239],
  [41, 200, 223],
  [87, 225, 192],
  [249, 219, 104],
  [252, 146, 72],
  [238, 69, 89],
];
const shades = Array.from({ length: 513 }, (_, i) => {
  const t = (i * 6) / 512,
    k = Math.min(5, Math.floor(t));
  return ramp[k].map((v, j) => Math.round(v + (ramp[k + 1][j] - v) * (t - k)));
});

function makeField(points) {
  // Inverse-square distance on the projection. Precompute the eight nearest
  // electrodes and their weights once per scan, independent of signal values.
  const n = 164,
    k = 8;
  const grid = document.createElement('canvas');
  grid.width = n;
  grid.height = n;
  const ctx = grid.getContext('2d'),
    pixels = ctx.createImageData(n, n);
  const ids = new Uint16Array(n * n * k),
    weight = new Float32Array(n * n * k);
  const neighbors = new Float64Array(k),
    inside = [];
  for (let row = 0; row < n; row++) {
    const y = (2 * row + 1) / n - 1;
    for (let col = 0; col < n; col++) {
      const x = (2 * col + 1) / n - 1;
      if (x * x + y * y > 1.035) continue;
      const cell = row * n + col,
        off = cell * k;
      inside.push(cell);
      neighbors.fill(Infinity);
      for (let j = 0; j < points.length; j++) {
        const pt = points[j],
          distance = (x - pt.x) ** 2 + (y - pt.y) ** 2;
        if (distance >= neighbors[k - 1]) continue;
        let at = k - 1;
        while (at > 0 && distance < neighbors[at - 1]) {
          neighbors[at] = neighbors[at - 1];
          ids[off + at] = ids[off + at - 1];
          at--;
        }
        neighbors[at] = distance;
        ids[off + at] = j;
      }
      const cut = neighbors[k - 1] * 1.3;
      for (let j = 0; j < k; j++)
        weight[off + j] = (1 - neighbors[j] / cut) ** 2 / Math.max(0.0001, neighbors[j]);
    }
  }
  return { grid, ctx, pixels, n, k, ids, weight, inside, levels: new Float32Array(n * n).fill(NaN) };
}

function prepareMap(state) {
  if (!state.field) {
    const points = sensors(state);
    state.field = { points, image: points.length ? makeField(points) : null };
  }
  const { points } = state.field;
  $('colorbar').hidden = !points.length;
  $('spatial').textContent = points.length ? 'Scalp potential' : 'Channel readings';
  $('map').setAttribute(
    'aria-label',
    points.length
      ? 'Scalp potential at the playhead using a standard electrode layout'
      : 'Selected channel readings at the playhead',
  );
  if (!points.length) {
    $('mapCaption').textContent = 'Offset from window median · Per-row scale';
    return;
  }
  // One symmetric colour range for the displayed window. Show potential
  // relative to the instantaneous arithmetic mean of mapped electrodes.
  const deviations = [];
  for (let j = 0; j < 32; j++) {
    const t = state.start + ((j + 0.5) / 32) * state.width;
    const v = points.map((p) => state.signals.value(p.i, t)).filter(Number.isFinite);
    const mean = v.reduce((a, b) => a + b, 0) / v.length;
    for (const x of v) deviations.push(Math.abs(x - mean));
  }
  const limit = nice(quantile(deviations, 0.975));
  state.field.limit = limit;
  $('low').textContent = '−' + limit + ' µV';
  $('high').textContent = '+' + limit + ' µV';
  $('mapCaption').textContent = points.length + ' electrodes · Standard layout';
}

function paintField(image, values, limit) {
  const { grid, ctx, pixels, k, ids, weight, inside } = image;
  const raw = pixels.data;
  for (const cell of inside) {
    let a = 0,
      b = 0;
    const off = cell * k;
    for (let j = 0; j < k; j++) {
      const value = values[ids[off + j]];
      if (!Number.isFinite(value)) continue;
      a += value * weight[off + j];
      b += weight[off + j];
    }
    const z = b ? a / b / limit : 0;
    const rgb = shades[clamp(Math.round((z + 1) * 256), 0, 512)];
    const pos = 4 * cell;
    image.levels[cell] = b ? z : NaN;
    raw[pos] = rgb[0];
    raw[pos + 1] = rgb[1];
    raw[pos + 2] = rgb[2];
    raw[pos + 3] = b ? 255 : 0;
  }
  ctx.putImageData(pixels, 0, 0);
  return grid;
}

// Trace interpolated level crossings in screen coordinates. Avoid discontinuous
// pixel-threshold outlines when a contour is between two grid samples.
function contours(g, image, x, y, r) {
  const { n, levels } = image;
  const stride = 2,
    step = (2 * r) / n,
    span = stride * step;
  g.beginPath();
  for (let row = 0; row < n - stride; row += stride) {
    for (let col = 0; col < n - stride; col += stride) {
      const idx = row * n + col;
      const a = levels[idx],
        b = levels[idx + stride],
        c = levels[idx + stride * (n + 1)],
        d = levels[idx + stride * n];
      const min = Math.max(-4, Math.ceil(5 * Math.min(a, b, c, d)));
      const max = Math.min(4, Math.floor(5 * Math.max(a, b, c, d)));
      if (!(min <= max)) continue;
      const left = x - r + (col + 0.5) * step,
        top = y - r + (row + 0.5) * step;
      for (let k = min; k <= max; k++) {
        const v = k * 0.2;
        let from = true;
        const hit = (u, w) => {
          if (from) g.moveTo(u, w);
          else g.lineTo(u, w);
          from = !from;
        };
        if (a < v !== b < v) hit(left + (span * (v - a)) / (b - a), top);
        if (b < v !== c < v) hit(left + span, top + (span * (v - b)) / (c - b));
        if (c < v !== d < v) hit(left + (span * (v - d)) / (c - d), top + span);
        if (d < v !== a < v) hit(left, top + (span * (v - a)) / (d - a));
      }
    }
  }
  g.strokeStyle = 'rgba(2,36,72,.3)';
  g.lineWidth = isStage() ? 1.1 : 0.8;
  g.stroke();
}

function bars(state, g, w, h) {
  const lines = state.series,
    pitch = (h - 8) / lines.length;
  const x1 = Math.max(70, w * 0.26),
    x2 = w - 89,
    mid = (x1 + x2) / 2;
  const size = clamp(pitch * 0.56, 9, 13);
  for (const line of lines) {
    const { i, ch, color, center, range } = line,
      y = 4 + (line.j + 0.5) * pitch;
    const value = state.signals.value(i, state.t);
    const delta = clamp((value - center) / range, -1, 1);
    const length = Math.max(0.5, (Math.abs(delta) * (x2 - x1)) / 2);
    text(g, short(ch.label, Math.floor((x1 - 20) / (size * 0.61))), 14, y, color, size + 'px ' + mono, 'left');
    rule(g, x1, y, x2, y, '#253951', 4);
    if (Number.isFinite(delta)) rule(g, mid, y, mid + Math.sign(delta) * length, y, color, 5);
    rule(g, mid, y - 6, mid, y + 6, '#a8bcd0');
    text(
      g,
      number(value, true) + ' ' + (ch.unit || 'a.u.'),
      w - 13,
      y,
      '#d5e1ef',
      Math.min(size, 11) + 'px ' + mono,
      'right',
    );
  }
}

function drawMap(state) {
  const { g, w, h } = surface($('map'));
  const { points, image, limit } = state.field;
  if (!points.length) {
    bars(state, g, w, h);
    return;
  }
  const x = w / 2,
    y = h * 0.524,
    r = Math.max(1, Math.min((w - 74) / 2.35, h * 0.438));
  state.field.geometry = { x, y, r };
  const values = points.map((p) => state.signals.value(p.i, state.t));
  const finite = values.filter(Number.isFinite);
  if (finite.length < 12) {
    state.field.voltages = null;
    text(g, 'No scalp data at this time', x, y, '#a6bdd5', '13px ' + sans);
    return;
  }
  const mean = finite.reduce((a, v) => a + v, 0) / finite.length;
  const referenced = values.map((v) => v - mean);
  state.field.voltages = referenced;
  const field = paintField(image, referenced, limit);
  const halo = g.createRadialGradient(x, y, r * 0.65, x, y, r * 1.115);
  halo.addColorStop(0, '#47cfe543');
  halo.addColorStop(1, '#47cfe500');
  disc(g, x, y, r * 1.115, halo);
  g.lineWidth = 1.7;
  g.strokeStyle = '#a6bdd8';
  g.lineCap = 'round';
  for (const direction of [-1, 1]) {
    g.beginPath();
    g.moveTo(x + direction * r * 0.99, y - 0.158 * r);
    g.bezierCurveTo(
      x + direction * r * 1.151,
      y - 0.23 * r,
      x + direction * r * 1.086,
      y + 0.193 * r,
      x + direction * r * 0.991,
      y + 0.159 * r,
    );
    g.stroke();
  }
  g.beginPath();
  g.moveTo(x - 0.135 * r, y - r * 0.99);
  g.lineTo(x, y - r * 1.134);
  g.lineTo(x + 0.135 * r, y - r * 0.99);
  g.stroke();
  g.save();
  g.beginPath();
  g.arc(x, y, r - 1, 0, Math.PI * 2);
  g.clip();
  g.imageSmoothingEnabled = true;
  g.imageSmoothingQuality = 'high';
  g.drawImage(field, x - r, y - r, 2 * r, 2 * r);
  contours(g, image, x, y, r);
  g.restore();
  disc(g, x, y, r + 1, null, '#b7cfeb', 1.4);
  const font = (isStage() ? '15px ' : '12px ') + mono;
  text(g, 'L', x - r * 1.13 - 13, y, '#b2c6db', font);
  text(g, 'R', x + r * 1.13 + 13, y, '#b2c6db', font);
  const scale = clamp(r / 114, 0.7, 1.5);
  for (let j = 0; j < points.length; j++) {
    const p = points[j],
      selected = state.chosen.includes(p.i);
    const a = x + p.x * r,
      b = y + p.y * r;
    if (Number.isFinite(values[j])) {
      disc(
        g,
        a,
        b,
        (selected ? 3.65 : 2.0) * scale,
        selected ? '#0b1b30' : '#07223bbc',
        selected ? '#fcffff' : '#edffffb0',
        selected ? 1.45 : 0.7,
      );
    } else disc(g, a, b, 2 * scale, null, '#fffc');
  }
}

export function probeMap(state, event) {
  const f = state.field,
    tip = $('mapTip');
  if (!f?.geometry || !f.voltages) {
    tip.hidden = true;
    return;
  }
  const rect = $('map').getBoundingClientRect();
  const { x, y, r } = f.geometry;
  const px = event.clientX - rect.left,
    py = event.clientY - rect.top;
  let best = 13,
    match = -1;
  f.points.forEach((p, i) => {
    const distance = Math.hypot(x + p.x * r - px, y + p.y * r - py);
    if (distance < best) {
      best = distance;
      match = i;
    }
  });
  if (match < 0) {
    tip.hidden = true;
    return;
  }
  tip.hidden = false;
  tip.textContent = f.points[match].name + '  ·  ' + number(f.voltages[match]) + ' µV';
  tip.style.left = clamp(px + 8, 4, rect.width - tip.offsetWidth - 4) + 'px';
  tip.style.top = clamp(py - 37, 2, rect.height - 36) + 'px';
}
