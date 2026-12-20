import {
  $,
  source,
  pretty,
  title,
  runLabel,
  clock,
  pad,
  nameOf,
  integer,
  request,
  defaultChannels,
  parseTime,
  number,
} from './model.js';

// Resolve symbols in this document so new controls can paint in a buffered
// presentation even when the machine loses its network connection.
let iconPrefix = './static/assets/icons.svg#';
export async function loadIcons() {
  try {
    const response = await fetch('./static/assets/icons.svg');
    if (!response.ok) return;
    const xml = new DOMParser().parseFromString(await response.text(), 'image/svg+xml');
    const sprite = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    sprite.setAttribute('aria-hidden', 'true');
    sprite.classList.add('sr');
    for (const symbol of xml.querySelectorAll('symbol')) {
      const copy = document.importNode(symbol, true);
      copy.id = 'bv-icon-' + copy.id;
      sprite.append(copy);
    }
    if (sprite.childElementCount) {
      document.body.prepend(sprite);
      iconPrefix = '#bv-icon-';
    }
  } catch {
    /* Individual controls retain the same-origin external fallback. */
  }
}

export function icon(name) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  const use = document.createElementNS(svg.namespaceURI, 'use');
  use.setAttribute('href', iconPrefix + name);
  svg.setAttribute('aria-hidden', 'true');
  svg.classList.add(name);
  svg.append(use);
  return svg;
}

export function element(tag, cls = '', value = null) {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (value !== null) el.textContent = value;
  return el;
}

function show(name) {
  const dialog = $(name);
  if (!dialog.open) dialog.showModal();
}

function describe(heading, ...children) {
  $('detailsTitle').textContent = heading;
  $('description').replaceChildren(...children.map((v) => (typeof v === 'string' ? element('p', '', v) : v)));
  show('details');
}

function pairs(data) {
  const dl = element('dl');
  for (const [key, value] of data) {
    if (value !== null && value !== undefined && value !== '') {
      dl.append(element('dt', '', key), element('dd', '', value));
    }
  }
  return dl;
}

function credits(scan) {
  const [name, url] = source[scan.dataset];
  const link = element('a', '', name);
  link.href = url;
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  link.append(icon('external-link'));
  return link;
}

function detail(state) {
  const scan = state.scan;
  if (!scan) return;
  const types = new Map();
  for (const c of scan.channels) types.set(c.kind, (types.get(c.kind) || 0) + 1);
  const fields = [
    ['Dataset', pretty(scan.dataset)],
    ['Release', scan.version],
    ['Scan', pad(scan.id, 4)],
    ['Origin', scan.synthetic ? 'Synthetic' : 'Recorded'],
    ['Run or partition', runLabel(scan)],
    ['Duration', clock(scan.seconds, 3)],
    ['Source reference', scan.ref || 'Unspecified'],
    ['Channels', [...types].map(([k, n]) => n + ' ' + k).join(', ')],
    ['Sampling rates', [...new Set(scan.channels.map((c) => c.hz + ' Hz'))].join(', ')],
    ['Annotations', integer(scan.events.length)],
  ];
  const descriptions =
    state.series?.map((l) => [
      l.ch.label,
      '±' + number(l.range) + ' ' + (l.ch.unit || 'a.u.') + (l.clipped ? ' · clipped' : ''),
    ]) ?? [];
  describe(
    'Recording details',
    pairs(fields),
    credits(scan),
    element('h3', '', 'Displayed amplitudes'),
    'Each trace is centred on its window median. Channels of the same type and unit share a gain. The right edge shows calibrated source readings at the playhead. Auto scale fits the largest finite peak of each channel group. A coloured tick flags a trace clipped by manual gain. Lower the gain to restore its peaks.',
    pairs(descriptions),
    'A.u. marks channels without a specified physical unit. Only the drawn traces are centred. Source samples and event times stay unchanged.',
  );
}

function mapGuide(state) {
  if (!state.field?.points.length) {
    describe(
      'Channel readings',
      'Each bar shows the change from that channel’s median over the visible interval. The number is the current calibrated reading. Each row uses the same scale as its trace.',
      'A scalp map needs at least 12 named, single-electrode EEG channels in voltage units. Bipolar differences, ECoG and MEG use bars so no electrode locations are invented.',
    );
    return;
  }
  const f = state.field;
  describe(
    'Reading the scalp map',
    'The nose faces up. L and R refer to the recorded person’s left and right. Outlined dots indicate selected channels. Hover or tap a dot for its potential.',
    'At each time the map subtracts the average of all mapped electrodes. The colour scale stays fixed within a window. The waveform readouts retain the source reference, so their numbers can differ.',
    'Positions come from a standard 10–05 template. The surface interpolates from nearby electrodes and does not localize activity inside the brain.',
    pairs([
      ['Mapped electrodes', f.points.length + ' of ' + state.scan.channels.length],
      ['Colour limits', '±' + f.limit + ' µV'],
      ['Playhead', clock(state.t, 3)],
    ]),
    element('h3', '', 'Mapped potentials at this time'),
    pairs(f.points.map((p, i) => [p.name, number(f.voltages?.[i]) + ' µV'])),
  );
}

function guide() {
  const keys = [
    ['K', 'Browse scans'],
    ['Space', 'Play or pause'],
    ['←  →', 'Move one second'],
    ['Shift + ←  →', 'Move one sample at the fastest rate'],
    ['[  ]', 'Previous or next annotation'],
    ['J', 'Jump to a time'],
    ['C', 'Choose channels'],
    ['L', 'Loop the visible window'],
    ['F', 'Presentation mode'],
    ['?', 'This guide'],
    ['Esc', 'Close a panel or leave full screen'],
  ];
  const dl = element('dl');
  for (const [shortcut, label] of keys) {
    const dt = element('dt');
    dt.append(element('kbd', '', shortcut));
    dl.append(dt, element('dd', '', label));
  }
  describe(
    'Using BrainVis',
    'Choose Browse scans to find a recording. Click the waveforms or drag the timeline to move the playhead. Select any annotation to jump to its exact onset.',
    'Coloured bands mark labelled intervals. Diamonds mark single events with no recorded duration. Annotations come from the collection. They are not model predictions or clinical diagnoses.',
    'Present enlarges the current cue. Short recordings load into this tab for uninterrupted playback. Loop keeps any visible window ready to replay.',
    'The marker colour identifies an activity. The trace colour identifies a channel. Open recording details to see the units and amplitude scales.',
    dl,
  );
}

const clean = (value) =>
  String(value)
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '');
const pageSize = 40;
let catalog,
  loading,
  filtered = [],
  pageNo = 0;
let state, controls;
export async function loadCatalog() {
  if (catalog) return catalog;
  if (loading) return loading;
  loading = request('./api/catalog')
    .then((items) => {
      const sets = new Map(),
        labels = new Set();
      for (const s of items) {
        sets.set(s.dataset, (sets.get(s.dataset) || 0) + 1);
        s.tasks = [...new Set(s.labels.map((label) => nameOf({ label })))];
        s.tasks.forEach((l) => labels.add(l));
        s.summary = title(s);
        s.search = clean(
          [
            s.dataset,
            pretty(s.dataset),
            source[s.dataset]?.[0],
            s.summary,
            'scan ' + pad(s.id, 4),
            'scan ' + s.id,
            runLabel(s),
            s.channels + ' channels',
            s.hz + ' hz',
            s.synthetic ? 'synthetic' : 'recorded',
            ...s.labels,
            ...s.tasks,
          ].join(' '),
        );
      }
      $('dataset').replaceChildren(new Option('All datasets', ''));
      for (const [name, n] of [...sets].sort()) {
        $('dataset').add(new Option(pretty(name) + ' (' + integer(n) + ')', name));
      }
      $('task').replaceChildren(
        new Option('All annotations', ''),
        new Option('Annotated scans', '*'),
        new Option('No annotations', '-'),
      );
      for (const name of [...labels].sort()) $('task').add(new Option(name, name));
      catalog = items;
      return catalog;
    })
    .finally(() => {
      loading = null;
    });
  return loading;
}

function filterScans() {
  if (!catalog) return;
  const dataset = $('dataset').value,
    task = $('task').value;
  const query = $('search').value.trim();
  const exact = query.match(/(?:^|\s)(?:scan\s*#?\s*|#)(\d+)\b/i);
  const tokens = query
    .replace(/(?:^|\s)(?:scan\s*#?\s*|#)\d+\b/i, ' ')
    .toLowerCase()
    .split(/\s+/)
    .map(clean)
    .filter(Boolean);
  filtered = catalog.filter((s) => {
    if (exact && s.id !== Number(exact[1])) return false;
    if (dataset && dataset !== s.dataset) return false;
    if (task === '*' && !s.events) return false;
    if (task === '-' && s.events) return false;
    if (task && !['*', '-'].includes(task) && !s.tasks.includes(task)) return false;
    return tokens.every((t) => s.search.includes(t));
  });
  const sort = $('sort').value;
  if (sort === 'time') filtered.sort((a, b) => b.seconds - a.seconds);
  if (sort === 'events') filtered.sort((a, b) => b.events - a.events);
  if (sort === 'featured' && !dataset) {
    const picks = new Map();
    for (const s of filtered) {
      const prev = picks.get(s.dataset);
      if (!prev || (!prev.events && s.events) || (s.dataset === 'EEGMMI' && prev.run !== '04' && s.run === '04'))
        picks.set(s.dataset, s);
    }
    const seen = new Set(picks.values());
    const examples = Object.keys(source)
      .map((name) => picks.get(name))
      .filter(Boolean);
    filtered = [...examples, ...filtered.filter((s) => !seen.has(s))];
  }
  if (tokens.length === 1 && /^\d+$/.test(tokens[0])) {
    const id = Number(tokens[0]);
    filtered.sort((a, b) => (b.id === id) - (a.id === id));
  }
  pageNo = 0;
  renderPage();
}

function renderPage() {
  const count = filtered.length,
    nPages = Math.max(1, Math.ceil(count / pageSize));
  const results = $('results');
  results.replaceChildren();
  $('resultsCount').textContent = integer(count) + (count === 1 ? ' scan' : ' scans');
  $('pages').hidden = nPages <= 1;
  $('page').textContent = 'Page ' + (pageNo + 1) + ' of ' + nPages;
  $('backPage').disabled = !pageNo;
  $('nextPage').disabled = pageNo + 1 >= nPages;
  if (!count) {
    const clear = element('button', 'outline', 'Clear filters');
    clear.onclick = reset;
    results.append(element('p', 'no-items', 'No scans match these filters.'), clear);
    return;
  }
  for (const s of filtered.slice(pageNo * pageSize, (pageNo + 1) * pageSize)) {
    const btn = element('button', 'result');
    const series = element('span', 'series', pretty(s.dataset));
    series.append(element('small', '', 'Scan ' + pad(s.id, 4)));
    const main = element('span', 'main', s.summary);
    main.append(
      element(
        'small',
        '',
        [
          runLabel(s),
          s.synthetic ? 'Synthetic' : '',
          integer(s.events) + (s.events === 1 ? ' marker' : ' markers'),
          s.channels + ' ch',
        ]
          .filter(Boolean)
          .join(' · '),
      ),
    );
    main.append(element('small', 'result-mobile', s.hz + ' Hz · ' + clock(s.seconds)));
    btn.append(
      series,
      main,
      element('span', 'num', s.hz + ' Hz'),
      element('span', 'num', clock(s.seconds)),
      icon('chevron-right'),
    );
    btn.setAttribute('aria-current', String(s.id === state.scan?.id));
    btn.onclick = () => {
      const task = $('task').value;
      $('library').close();
      controls.open({ id: s.id, task });
    };
    results.append(btn);
  }
  results.scrollTop = 0;
}

function reset() {
  $('search').value = '';
  $('dataset').value = '';
  $('task').value = '';
  filterScans();
}

export async function browse() {
  controls.pause();
  show('library');
  $('search').focus();
  $('search').select();
  if (!catalog) {
    $('results').replaceChildren(element('p', 'no-items', 'Reading the scan catalogue…'));
    $('pages').hidden = true;
  }
  try {
    await loadCatalog();
    filterScans();
  } catch (e) {
    const retry = element('button', 'outline', 'Try again');
    retry.onclick = browse;
    $('results').replaceChildren(element('p', 'no-items', 'The catalogue could not be loaded.'), retry);
  }
}

let selection = [];
function listChannels() {
  const target = $('channelList');
  target.replaceChildren();
  state.scan.channels.forEach((ch, i) => {
    const btn = element('button', 'channel', ch.label);
    btn.append(element('small', '', [ch.kind, ch.unit || 'a.u.', ch.hz + ' Hz'].join(' · ')));
    btn.dataset.index = i;
    btn.onclick = () => {
      if (selection.includes(i)) selection = selection.filter((k) => k !== i);
      else if (selection.length < controls.limit()) selection.push(i);
      updateChannels();
    };
    target.append(btn);
  });
  updateChannels();
}

function updateChannels() {
  const filter = clean($('channelSearch').value);
  const limit = controls.limit();
  for (const btn of $('channelList').children) {
    const on = selection.includes(Number(btn.dataset.index));
    btn.hidden = !clean(btn.textContent).includes(filter);
    btn.setAttribute('aria-pressed', String(on));
    btn.disabled = !on && selection.length >= limit;
  }
  $('channelCount').textContent = selection.length + ' of ' + limit + ' selected';
  $('apply').disabled = !selection.length || selection.length > limit;
}

export function channelPicker() {
  if (!state.scan || !state.layout) return;
  controls.pause();
  selection = [...state.chosen];
  $('channelSearch').value = '';
  listChannels();
  show('channelPicker');
  $('channelSearch').focus();
}

export function jumpDialog() {
  if (!state.scan) return;
  controls.pause();
  $('invalidTime').textContent = '';
  $('time').value = clock(state.t, 3);
  show('jumpTo');
  $('time').select();
}

export function setupDialogs(shared, actions) {
  state = shared;
  controls = actions;
  for (const el of document.querySelectorAll('i[data-icon]')) el.replaceWith(icon(el.dataset.icon));
  for (const btn of document.querySelectorAll('.close')) btn.onclick = () => btn.closest('dialog').close();
  for (const dialog of document.querySelectorAll('dialog')) {
    dialog.addEventListener('click', (ev) => {
      if (ev.target !== dialog) return;
      const r = dialog.getBoundingClientRect();
      if (ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom)
        dialog.close();
    });
  }
  $('help').onclick = $('shortcuts').onclick = () => {
    controls.pause();
    guide();
  };
  $('info').onclick = () => {
    controls.pause();
    detail(state);
  };
  $('mapInfo').onclick = () => {
    controls.pause();
    mapGuide(state);
  };
  $('browse').onclick = $('choose').onclick = browse;
  $('search').oninput = filterScans;
  $('dataset').onchange = $('task').onchange = $('sort').onchange = filterScans;
  $('search').onkeydown = (ev) => {
    if (ev.key === 'Enter' || ev.key === 'ArrowDown') {
      ev.preventDefault();
      const btn = $('results').querySelector('.result');
      if (ev.key === 'Enter') btn?.click();
      else btn?.focus();
    }
  };
  $('results').onkeydown = (ev) => {
    if (!['ArrowDown', 'ArrowUp'].includes(ev.key)) return;
    ev.preventDefault();
    const next = ev.key === 'ArrowUp' ? ev.target.previousElementSibling : ev.target.nextElementSibling;
    if (next) next.focus();
    else if (ev.key === 'ArrowUp') $('search').focus();
  };
  $('backPage').onclick = () => {
    pageNo--;
    renderPage();
  };
  $('nextPage').onclick = () => {
    pageNo++;
    renderPage();
  };
  $('channels').onclick = channelPicker;
  $('channelSearch').oninput = updateChannels;
  $('defaultSet').onclick = () => {
    selection = defaultChannels(state.scan);
    updateChannels();
  };
  $('clear').onclick = () => {
    selection = [];
    updateChannels();
  };
  $('apply').onclick = () => {
    $('channelPicker').close();
    controls.choose(selection);
  };
  $('jump').onclick = jumpDialog;
  $('timeForm').onsubmit = (ev) => {
    ev.preventDefault();
    const t = parseTime($('time').value);
    if (!Number.isFinite(t) || t < 0 || t >= state.scan.seconds) {
      $('invalidTime').textContent =
        'Enter a time between zero and ' + clock(state.scan.seconds, 3) + ' (exclusive).';
    } else {
      $('jumpTo').close();
      controls.seek(t);
    }
  };
}
