// Shared recording coordinates. Time is elapsed since the start of the scan.
export const $ = (id) => document.getElementById(id);
export const clamp = (x, lo, hi) => Math.max(lo, Math.min(hi, x));
export const pad = (n, length = 2) => String(n).padStart(length, '0');
export const integer = (n) => n.toLocaleString('en-US');
export const safeName = (name) => name.replace(/^EEG /, '');
export const tones = ['#52ebcd', '#50dfda', '#55d4ef', '#6cc4ff', '#86afff', '#a2a1ff', '#b59bff', '#cd9bfa'];
export const tone = (i, n) => tones[Math.round((i * (tones.length - 1)) / Math.max(1, n - 1))];

export function clock(seconds, digits = 0) {
  const ticks = Math.round(Math.max(0, seconds) * 10 ** digits);
  const s = Math.floor(ticks / 10 ** digits);
  const frac = digits ? '.' + pad(ticks % 10 ** digits, digits) : '';
  return (
    (s >= 3600 ? pad(Math.floor(s / 3600)) + ':' : '') + pad(Math.floor(s / 60) % 60) + ':' + pad(s % 60) + frac
  );
}

export function parseTime(value) {
  if (!/^(?:\d+:){0,2}\d+(?:\.\d+)?$/.test(value.trim())) return NaN;
  const parts = value.trim().split(':').map(Number);
  if (parts.slice(1).some((x) => x >= 60)) return NaN;
  return parts.reduce((t, v) => 60 * t + v, 0);
}

export function number(x, compact = false) {
  if (!Number.isFinite(x)) return '—';
  const digits = Math.abs(x) >= (compact ? 100 : 1000) ? 0 : 1;
  return x.toFixed(digits).replace(/^-/, '−');
}

export const source = {
  EEGMMI: ['EEG Motor Movement/Imagery', 'https://physionet.org/content/eegmmidb/1.0.0/'],
  BCICIV_1: ['BCI Competition IV · Dataset 1', 'https://www.bbci.de/competition/iv/desc_1.html'],
  BCICIV_2a: ['BCI Competition IV · Dataset 2a', 'https://www.bbci.de/competition/iv/'],
  BCICIV_2b: ['BCI Competition IV · Dataset 2b', 'https://www.bbci.de/competition/iv/'],
  BCICIV_3: ['BCI Competition IV · Dataset 3', 'https://www.bbci.de/competition/iv/'],
  BCICIV_4: ['BCI Competition IV · Dataset 4', 'https://www.bbci.de/competition/iv/'],
  'Sleep-EDF': ['Sleep-EDF Expanded', 'https://physionet.org/content/sleep-edfx/1.0.0/'],
  'CHB-MIT': ['CHB-MIT Scalp EEG', 'https://physionet.org/content/chbmit/1.0.0/'],
  HGD: ['High-Gamma Dataset', 'https://web.gin.g-node.org/robintibor/high-gamma-dataset'],
  OpenBMI: ['OpenBMI', 'https://gigadb.org/dataset/100542'],
};

export const pretty = (dataset) => dataset.replace('BCICIV_', 'BCI IV-');
export const runLabel = (scan) =>
  scan.run
    ? 'Run ' + scan.run
    : {
        train: 'Training',
        test: 'Test',
        calib: 'Calibration',
        eval: 'Evaluation',
        evaluation: 'Evaluation',
      }[scan.split] || '';

export function title(scan) {
  const tags = scan.labels ?? scan.events.map((e) => e.label || '');
  if (scan.dataset === 'EEGMMI') {
    const n = Number(scan.run);
    if (n === 1 || n === 2) return n === 1 ? 'Eyes open' : 'Eyes closed';
    return (
      (n % 2 === 0 ? 'Motor imagery' : 'Motor execution') +
      ([3, 4, 7, 8, 11, 12].includes(n) ? ' · Hands' : ' · Hands and feet')
    );
  }
  if (scan.dataset === 'OpenBMI') {
    if (tags.some((t) => t.startsWith('ERP:'))) return 'Event-related potentials';
    if (tags.some((t) => t.startsWith('SSVEP:'))) return 'Visual evoked potentials';
    if (tags.some((t) => t.startsWith('MI:'))) return 'Motor imagery';
    return 'Resting state';
  }
  return (
    {
      BCICIV_1: 'Motor imagery',
      BCICIV_2a: 'Four-class motor imagery',
      BCICIV_2b: 'Hand motor imagery',
      BCICIV_3: 'Wrist movement',
      BCICIV_4: 'Finger movement',
      HGD: 'Motor execution',
      'CHB-MIT': 'Scalp EEG',
      'Sleep-EDF': 'Overnight sleep',
    }[scan.dataset] ?? 'Recording'
  );
}

const labels = {
  'MI:left': 'Left hand',
  'MI:right': 'Right hand',
  'MI:foot': 'Foot',
  'MI:feet': 'Feet',
  'MI:both_hands': 'Both hands',
  'MI:tongue': 'Tongue',
  'execution:both_hands': 'Both hands',
  'execution:right': 'Right hand',
  'execution:left': 'Left hand',
  'execution:feet': 'Feet',
  'ERP:nontarget': 'Non-target',
  'ERP:target': 'Target',
  'SSVEP:up': 'Up',
  'SSVEP:down': 'Down',
  'SSVEP:left': 'Left',
  'SSVEP:right': 'Right',
  '1 - right': 'Right',
  '2 - forward': 'Forward',
  '3 - left': 'Left',
  '4 - backward': 'Backward',
  'Sleep stage R': 'REM sleep',
  'Sleep stage W': 'Awake',
  'Sleep stage ?': 'Unscored',
  run_start: 'Run start',
  trial_start: 'Trial start',
  rest: 'Rest',
  artifact: 'Artifact',
  seizure: 'Seizure',
};

export function nameOf(event) {
  return labels[event.label] || event.label || (event.code ? 'Marker ' + event.code : 'Unlabelled');
}
export const isPoint = (event) => !(event.duration > 0);
export function colorOf(event) {
  const label = (event.label || '').toLowerCase();
  if (label === 'seizure' || label === 'artifact') return '#ff858f';
  if (label.includes('right') || label === 'erp:target' || label === 'sleep stage r') return '#ffb765';
  if (label.includes('left') || label === 'sleep stage 1') return '#56e1c8';
  if (label.includes('feet') || label.includes('foot') || label === 'sleep stage 2') return '#9db2ff';
  if (label === 'rest' || label === 'sleep stage w') return '#9eb0ca';
  if (label.includes('start') || !label || label === 'erp:nontarget') return '#8098bb';
  if (label.includes('both') || label === 'sleep stage 3') return '#d0a5ff';
  return '#78d7fb';
}

export function decorate(scan) {
  for (const e of scan.events) {
    e.name = nameOf(e);
    e.color = colorOf(e);
    e.end = e.t + (e.duration || 0);
  }
  const seen = new Set();
  for (const ch of scan.channels) {
    let label = safeName(ch.name);
    if (seen.has(label)) label += ' #' + (ch.ordinal + 1);
    seen.add(label);
    ch.label = label;
  }
  return scan;
}

export function suggestedTime(scan) {
  // Choose a labelled movement or stimulus when available, without inventing a cue.
  const action = scan.events.find((e) =>
    /^(MI:|execution:|ERP:target|SSVEP:|seizure|Sleep stage [1234R])/.test(e.label || ''),
  );
  if (action) return action.t + Math.min(2, (action.duration || 0) / 2);
  const first = scan.events.find((e) => e.t > 0 && e.t < scan.seconds);
  return first?.t ?? Math.min(4, scan.seconds / 2);
}

export function defaultChannels(scan) {
  const order = ['FC3', 'FCZ', 'FC4', 'C3', 'CZ', 'C4', 'CP3', 'CP4'];
  const preferred = order
    .map((n) => scan.channels.findIndex((c) => c.name.toUpperCase() === n && c.kind === 'EEG'))
    .filter((i) => i >= 0);
  if (preferred.length === 8) return preferred;
  const indices = scan.channels.map((_, i) => i);
  return indices.filter((i) => scan.channels[i].name !== '-').slice(0, 8);
}

export function activeAt(events, time) {
  return events.filter((e) => e.t <= time && (isPoint(e) ? time - e.t < 0.0005 : time < e.end));
}

export function cursorIndex(events, time) {
  let lo = 0,
    hi = events.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (events[mid].t <= time) lo = mid + 1;
    else hi = mid;
  }
  return lo - 1;
}

export function readParams() {
  const p = new URLSearchParams(location.hash.slice(1));
  const id = p.get('scan');
  const numeric = (value) =>
    value !== null && /^\d+(\.\d+)?$/.test(value) && isFinite(Number(value)) ? Number(value) : null;
  const ch = p.get('ch') || '';
  return {
    id: id && /^[1-9]\d{0,9}$/.test(id) ? Number(id) : 'start',
    t: numeric(p.get('t')),
    s: numeric(p.get('s')),
    w: numeric(p.get('w')),
    gain: numeric(p.get('gain')),
    channels: ch
      .split(',')
      .filter((c) => /^\d{1,3}$/.test(c))
      .map(Number),
  };
}

export async function request(url, signal, raw = false) {
  const response = await fetch(url, { signal, cache: 'no-store', credentials: 'omit' });
  if (!response.ok) {
    throw new Error(
      response.status === 404
        ? 'This scan is outside the available collection.'
        : 'The server could not return that window.',
    );
  }
  return raw ? response.arrayBuffer() : response.json();
}

export class Signals {
  constructor(scan) {
    this.scan = scan;
    this.parts = new Map();
    this.pending = new Map();
    this.last = Math.ceil(scan.seconds / scan.chunk) - 1;
  }
  clear() {
    this.closed = true;
    for (const p of this.pending.values()) p.controller.abort();
    this.pending.clear();
    this.parts.clear();
  }
  get(index) {
    if (this.parts.has(index) || index < 0 || index > this.last) return Promise.resolve();
    if (this.pending.has(index)) return this.pending.get(index).work;
    const controller = new AbortController();
    const work = request('./api/scans/' + this.scan.id + '/chunks/' + index, controller.signal, true)
      .then((buffer) => {
        const count = this.scan.channels.length;
        const view = new DataView(buffer);
        let offset = count * 4;
        const rows = this.scan.channels.map((c, i) => {
          const len = view.getUint32(i * 4, true);
          const first = Math.min(c.n, Math.ceil(index * this.scan.chunk * c.hz));
          const stop = Math.min(c.n, Math.ceil((index + 1) * this.scan.chunk * c.hz));
          if (len !== stop - first) throw new Error('The sample count does not match the recording.');
          const row = new Float32Array(buffer, offset, len);
          offset += 4 * len;
          return row;
        });
        if (offset !== buffer.byteLength) throw new Error('The waveform is incomplete.');
        this.parts.set(index, rows);
      })
      .finally(() => {
        if (this.pending.get(index)?.controller === controller) this.pending.delete(index);
      });
    this.pending.set(index, { work, controller });
    return work;
  }
  async prepare() {
    // Rehearse short recordings in this tab, without saving waveform data
    // to disk or relying on an internet connection for the rest of the talk.
    const bytes = this.scan.channels.reduce((sum, c) => sum + c.n * 4, 0);
    if (bytes > 24 * 1024 ** 2 || this.last > 60 || this.bufferAll) return false;
    this.bufferAll = true;
    try {
      for (let index = 0; index <= this.last; index++) {
        await this.get(index);
        if (this.closed) return false;
      }
      return true;
    } catch (error) {
      this.bufferAll = false;
      return false;
    }
  }
  range(start, end) {
    const first = Math.floor(start / this.scan.chunk);
    const last = Math.min(this.last, Math.ceil(end / this.scan.chunk) - 1);
    return Array.from({ length: Math.max(1, last - first + 1) }, (_, i) => first + i);
  }
  ready(start, end) {
    return this.range(start, end).every((i) => this.parts.has(i));
  }
  async load(start, end) {
    const ids = this.range(start, end);
    const keep = (i) => this.bufferAll || (i >= ids[0] - 3 && i <= ids.at(-1) + 3);
    for (const [i, p] of this.pending) {
      if (!keep(i)) {
        p.controller.abort();
        this.pending.delete(i);
      }
    }
    for (const i of this.parts.keys()) if (!keep(i)) this.parts.delete(i);
    await Promise.all(ids.map((i) => this.get(i)));
  }
  value(i, t) {
    const ch = this.scan.channels[i];
    const sample = Math.floor(t * ch.hz + 1e-7);
    if (sample < 0 || sample >= ch.n) return NaN;
    const index = Math.floor(sample / ch.hz / this.scan.chunk);
    return this.parts.get(index)?.[i][sample - Math.ceil(index * this.scan.chunk * ch.hz)] ?? NaN;
  }
  rows(i, start, end) {
    const ch = this.scan.channels[i],
      rows = [];
    for (const k of this.range(start, end)) {
      const x = this.parts.get(k)?.[i];
      if (!x) continue;
      const first = Math.ceil(k * this.scan.chunk * ch.hz);
      const a = Math.max(0, Math.ceil(start * ch.hz - 1e-7) - first);
      const b = Math.min(x.length, Math.ceil(end * ch.hz - 1e-7) - first);
      if (b > a) rows.push({ first: first + a, samples: x.subarray(a, b) });
    }
    return rows;
  }
}
