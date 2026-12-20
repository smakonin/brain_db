import {
  $,
  Signals,
  activeAt,
  clamp,
  clock,
  cursorIndex,
  decorate,
  defaultChannels,
  integer,
  isPoint,
  nameOf,
  pad,
  pretty,
  readParams,
  request,
  runLabel,
  suggestedTime,
  title,
} from './model.js';
import { hover, probeMap, traces, updateCursor } from './render.js';
import {
  browse,
  channelPicker,
  element,
  icon,
  jumpDialog,
  loadCatalog,
  loadIcons,
  setupDialogs,
} from './dialogs.js';

const state = { scan: null, t: 0, start: 0, width: 8, gain: 1, chosen: [], positions: null };
let playing = false,
  loop = false,
  frame = 0,
  lastTick = 0,
  serial = 0,
  loading = false,
  abort;
let pending,
  noticeTimer,
  resizeTimer,
  seekTimer,
  holdScrollUntil = 0;
let shown = [],
  focusIndex = -2,
  highlighted = new Set(),
  retryAction = null;
const template = request('./static/sensors.json').catch(() => null);
const channelLimit = () => Math.min(12, state.scan?.channels.length ?? 12);
const lastTime = () => Math.max(0, state.scan.seconds - 1 / state.hz);
const visible = () => state.scan && !loading && !!state.layout && $('failure').hidden;

function notify(text) {
  clearTimeout(noticeTimer);
  $('notice').textContent = text;
  $('notice').hidden = false;
  noticeTimer = setTimeout(() => ($('notice').hidden = true), 3600);
}

function busy(on, text = 'Loading signal…') {
  loading = on;
  clearTimeout(pending);
  $('busyText').textContent = text;
  if (on) {
    $('failure').hidden = true;
    pending = setTimeout(() => {
      $('busy').hidden = false;
    }, 130);
  } else $('busy').hidden = true;
  $('signal').setAttribute('aria-busy', String(on));
}

function fail(err, again) {
  busy(false);
  pause();
  retryAction = again;
  $('failure').querySelector('p').textContent =
    err.message === 'This scan is outside the available collection.'
      ? err.message
      : 'The window could not be loaded. Check the connection or choose another scan.';
  $('failure').hidden = false;
}

function save() {
  if (!state.scan || !state.layout || loading) return;
  const params = new URLSearchParams({
    scan: state.scan.id,
    t: +state.t.toFixed(7),
    s: +state.start.toFixed(7),
    w: state.width,
    ch: state.chosen.join(','),
    gain: state.gain,
  });
  history.replaceState(null, '', '#' + params);
}

function setLoop(on) {
  loop = on;
  $('loop').setAttribute('aria-pressed', String(on));
  $('loop').title = on ? 'Stop looping the window (L)' : 'Loop the visible window (L)';
}

function setPlaying(on) {
  playing = on;
  $('play').replaceChildren(icon(on ? 'pause' : 'play'));
  $('play').setAttribute('aria-label', on ? 'Pause' : 'Play');
}

function pause() {
  if (playing) {
    setPlaying(false);
    save();
  }
  cancelAnimationFrame(frame);
}

function stageCue() {
  const t = state.t,
    events = state.scan.events;
  const index = cursorIndex(events, t);
  const current = activeAt(events, t);
  const primary =
    current.find((e) => !['trial_start', 'run_start'].includes(e.label) && e.label) ?? current.at(-1);
  const last = events[index];
  const e = primary || (last && isPoint(last) ? last : null);
  const panel = $('stageCue');
  panel.hidden = !e;
  if (!e) return;
  if (state.lastCue === e) return;
  state.lastCue = e;
  const prefix = isPoint(e) ? 'Last marker · ' + clock(e.t, 3) : clock(e.t, 3) + ' – ' + clock(e.end, 3);
  panel.style.setProperty('--cue', e.color);
  $('cueTime').textContent = prefix;
  $('cueName').textContent = e.name;
}

function updateEvents(force = false) {
  stageCue();
  const idx = cursorIndex(shown, state.t);
  const active = new Set(activeAt(shown, state.t));
  for (const e of highlighted) if (!active.has(e)) e.button?.removeAttribute('aria-current');
  for (const e of active) if (!highlighted.has(e)) e.button?.setAttribute('aria-current', 'true');
  highlighted = active;
  if (!force && idx === focusIndex) return;
  focusIndex = idx;
  if (performance.now() < holdScrollUntil && !force) return;
  const event = shown[Math.max(0, idx)],
    box = $('events');
  if (event?.button) {
    const btn = event.button;
    const y = btn.getBoundingClientRect().top - box.getBoundingClientRect().top;
    if (force || y < 2 || y + btn.offsetHeight > box.clientHeight - 2)
      box.scrollTop += y - (box.clientHeight - btn.offsetHeight) / 2;
  }
}

function renderEvents(setup = false) {
  const events = state.scan.events;
  if (setup) {
    $('eventFilter').replaceChildren(new Option('All annotations', ''));
    for (const name of [...new Set(events.map((e) => e.name))].sort())
      $('eventFilter').add(new Option(name, name));
    $('eventFilters').hidden = true;
    $('filter').classList.remove('active');
    $('filter').disabled = !events.length;
  }
  const f = $('eventFilter').value;
  shown = events.filter((e) => !f || e.name === f);
  const log = $('events'),
    frag = document.createDocumentFragment();
  $('eventCount').textContent = f
    ? integer(shown.length) + ' / ' + integer(events.length)
    : integer(shown.length);
  holdScrollUntil = 0;
  highlighted = new Set();
  focusIndex = -2;
  $('prev').disabled = $('next').disabled = !shown.length;
  for (const e of shown) {
    const item = element('div');
    item.setAttribute('role', 'listitem');
    const point = isPoint(e),
      duration = point ? 'Point' : e.duration >= 600 ? clock(e.duration) : +e.duration.toFixed(4) + ' s';
    const row = element('button', point ? 'event point' : 'event');
    row.style.setProperty('--cue', e.color);
    row.title =
      e.name +
      ' · ' +
      clock(e.t, 3) +
      (point ? ' · Point' : ' – ' + clock(e.end, 3)) +
      (e.code ? ' · Code ' + e.code : '') +
      (e.end > state.scan.seconds ? ' · Extends beyond scan' : '');
    row.append(
      element('time', '', clock(e.t, 3)),
      element('span', 'pip'),
      element('span', 'event-name', e.name),
      element('small', '', duration),
    );
    row.onclick = () => goEvent(e);
    if (e.t >= state.scan.seconds) {
      row.disabled = true;
      row.title += ' · Outside the waveform';
    }
    e.button = row;
    item.append(row);
    frag.append(item);
  }
  if (!shown.length) frag.append(element('p', 'no-items', 'No annotations were supplied for this scan.'));
  log.replaceChildren(frag);
  log.scrollTop = 0;
  updateEvents(true);
}

function goEvent(e) {
  if (!e) return;
  holdScrollUntil = 0;
  pause();
  setLoop(false);
  seek(e.t, { center: true, forceLog: true });
}

function skip(direction) {
  if (!shown.length) return;
  const valid = shown.filter((e) => e.t < state.scan.seconds);
  const e =
    direction > 0
      ? valid.find((e) => e.t > state.t + 0.00001) || valid[0]
      : valid.findLast((e) => e.t < state.t - 0.00001) || valid.at(-1);
  goEvent(e);
}

function header() {
  const scan = state.scan;
  $('title').textContent = title(scan);
  $('collection').textContent = pretty(scan.dataset);
  $('scan').textContent = 'Scan ' + pad(scan.id, 4);
  $('run').textContent = runLabel(scan);
  $('synthetic').hidden = !scan.synthetic;
  document.title = title(scan) + ' · ' + pretty(scan.dataset) + ' · BrainVis';
  $('count').textContent = scan.channels.length;
  const rates = [...new Set(scan.channels.map((c) => c.hz))].sort((a, b) => a - b);
  $('rate').textContent = rates.join(' / ') + ' Hz';
  $('length').textContent = clock(scan.seconds);
  $('duration').textContent = '/ ' + clock(scan.seconds);
  $('meta').hidden = false;
  $('seek').max = lastTime();
  $('seek').step = 'any';
  $('waveTitle').textContent =
    scan.channels[0].kind === 'ECOG'
      ? 'ECoG signals'
      : scan.channels[0].kind === 'MEG'
        ? 'MEG signals'
        : scan.channels.some((c) => c.kind !== 'EEG')
          ? 'Signals'
          : 'EEG signals';
  $('footerStatus').textContent = 'brain_db · ' + pretty(scan.dataset);
}

function redraw() {
  $('nShowing').textContent = state.chosen.length;
  traces(state);
  updateCursor(state);
  updateEvents(true);
}

function prefetch() {
  if (!state.scan || !state.signals) return;
  const next = state.signals.range(state.start, state.start + state.width).at(-1) + 1;
  state.signals.get(next).catch(() => {});
}

async function seek(target, options = {}) {
  if (!state.scan || !Number.isFinite(target)) return;
  const t = clamp(target, 0, lastTime());
  let start = state.start;
  const span = state.width;
  if (options.start != null) start = options.start;
  if (options.center || t < start || t >= start + span || (!state.layout && options.start == null))
    start = clamp(Math.round((t - span * 0.5) * 1000) / 1000, 0, Math.max(0, state.scan.seconds - span));
  if (options.advance && !loop && t >= start + span * 0.91 && start + span < state.scan.seconds)
    start = Math.min(start + span * 0.66, state.scan.seconds - span);
  if (start < 0 || start > state.scan.seconds - span + 0.000001 || t < start || t >= start + span)
    start = clamp(t - span / 2, 0, Math.max(0, state.scan.seconds - span));
  const changed = start !== state.start || !state.layout || options.reset;
  const token = ++serial;
  if (!state.signals.ready(start, start + span)) {
    busy(true, 'Loading window…');
    try {
      await state.signals.load(start, start + span);
    } catch (err) {
      if (token === serial && err.name !== 'AbortError') fail(err, () => seek(target, options));
      return;
    }
    if (token !== serial) return;
  }
  if (loading) busy(false);
  $('failure').hidden = true;
  state.start = start;
  state.t = t;
  if (changed) {
    redraw();
    prefetch();
  } else {
    updateCursor(state);
    updateEvents(options.forceLog);
  }
  if (!playing) save();
  document.body.classList.add('ready');
}

async function open(params) {
  const token = ++serial;
  pause();
  setLoop(false);
  abort?.abort();
  abort = new AbortController();
  state.signals?.clear();
  clearTimeout(seekTimer);
  state.lastCue = null;
  $('stageCue').hidden = true;
  $('buffered').hidden = true;
  state.scan = null;
  state.layout = null;
  state.series = null;
  state.field = null;
  state.signals = null;
  shown = [];
  highlighted = new Set();
  $('events').replaceChildren();
  $('eventCount').textContent = '';
  $('rowScale').textContent = '';
  $('jump').textContent = '00:00.000';
  $('duration').textContent = '';
  $('nShowing').textContent = '';
  $('filter').disabled = true;
  $('eventFilters').hidden = true;
  $('cursor').hidden = true;
  $('hover').hidden = true;
  $('mapTip').hidden = true;
  $('traceLabels').replaceChildren();
  $('meta').hidden = true;
  $('collection').textContent = 'Brain database';
  $('scan').textContent = '';
  $('run').textContent = '';
  $('title').textContent = 'Opening scan…';
  $('synthetic').hidden = true;
  $('colorbar').hidden = true;
  $('mapCaption').textContent = '';
  $('footerStatus').textContent = 'Connecting to brain_db';
  document.body.classList.remove('ready');
  for (const id of ['traces', 'map', 'overview'])
    $(id).getContext('2d').clearRect(0, 0, $(id).width, $(id).height);
  busy(true, 'Opening scan…');
  try {
    const [scan, positions] = await Promise.all([request('./api/scans/' + params.id, abort.signal), template]);
    if (token !== serial) return;
    state.positions = positions;
    state.scan = decorate(scan);
    state.hz = Math.max(...scan.channels.map((c) => c.hz));
    state.signals = new Signals(scan);
    state.chosen = [...new Set(params.channels ?? [])].filter((i) => scan.channels[i]).slice(0, channelLimit());
    if (!state.chosen.length) state.chosen = defaultChannels(scan);
    const options = [...$('window').options];
    for (const opt of options) opt.disabled = +opt.value > Math.max(1, scan.seconds);
    const allowed = options.filter((opt) => !opt.disabled).map((opt) => Number(opt.value));
    state.width = Math.min(scan.seconds, allowed.includes(params.w) ? params.w : Math.min(8, allowed.at(-1)));
    $('window').value = String(Math.max(1, state.width));
    state.gain = [0.25, 0.5, 1, 2, 4].includes(params.gain) ? params.gain : 1;
    $('gain').value = String(state.gain);
    const event = scan.events.find((e) => nameOf(e) === params.task);
    state.t = clamp(event?.t ?? params.t ?? suggestedTime(scan), 0, lastTime());
    state.start = 0;
    header();
    renderEvents(true);
    await seek(state.t, { start: params.s, reset: true });
    if (state.scan === scan && state.layout) {
      setTimeout(() => loadCatalog().catch(() => {}), 550);
      if (document.body.classList.contains('presenting')) bufferPresentation();
    }
  } catch (err) {
    if (token === serial && err.name !== 'AbortError') {
      $('title').textContent = 'Scan unavailable';
      $('footerStatus').textContent = 'No scan selected';
      fail(err, () => open(params));
    }
  }
}

async function tick(now) {
  if (!playing) return;
  if (now - lastTick < 1000 / 36) {
    frame = requestAnimationFrame(tick);
    return;
  }
  const dt = Math.min(0.15, (now - lastTick) / 1000) * Number($('speed').value);
  lastTick = now;
  let t = state.t + dt;
  const end = state.start + state.width;
  if (loop && t >= end) t = state.start + ((t - end) % state.width);
  if (t >= state.scan.seconds) {
    pause();
    await seek(lastTime());
    return;
  }
  const wait = seek(t, { advance: true });
  const buffering = loading;
  await wait;
  if (buffering) lastTick = performance.now();
  if (playing) frame = requestAnimationFrame(tick);
}

async function togglePlayback() {
  if (playing) {
    pause();
    return;
  }
  if (!visible()) return;
  if (state.t >= lastTime() - 0.000001 && !loop) await seek(0, { center: true });
  if (!visible()) return;
  setPlaying(true);
  lastTick = performance.now();
  frame = requestAnimationFrame(tick);
}

function selection(chosen) {
  if (!visible()) return;
  state.chosen = [...chosen];
  redraw();
  save();
}

function rescale() {
  if (!state.scan) return;
  pause();
  setLoop(false);
  state.width = Math.min(Number($('window').value), state.scan.seconds);
  state.gain = Number($('gain').value);
  seek(state.t, { center: true, reset: true });
}

async function copyLink() {
  if (!visible()) return;
  save();
  try {
    await navigator.clipboard.writeText(location.href);
    notify('View link copied');
  } catch (error) {
    const input = element('textarea');
    input.value = location.href;
    input.setAttribute('readonly', '');
    input.className = 'sr';
    document.body.append(input);
    input.select();
    const success = document.execCommand('copy');
    input.remove();
    if (success) notify('View link copied');
    else window.prompt('Copy this view link', location.href);
  }
}

async function bufferPresentation() {
  if (!visible()) return;
  const signals = state.signals;
  const ready = await signals.prepare();
  if (ready && signals === state.signals) $('buffered').hidden = false;
}

function setStage(on) {
  document.body.classList.toggle('presenting', on);
  $('present').setAttribute('aria-pressed', String(on));
  $('present').replaceChildren(icon(on ? 'minimize' : 'maximize'), element('span', '', on ? 'Exit' : 'Present'));
  if (visible()) redraw();
  if (on) bufferPresentation();
}

async function present() {
  const on = !document.body.classList.contains('presenting');
  setStage(on);
  try {
    if (!on && document.fullscreenElement) await document.exitFullscreen();
    else if (on && document.fullscreenEnabled) await document.documentElement.requestFullscreen();
  } catch (err) {
    if (on) notify('Using presentation layout in this window');
  }
}

function shortcut(ev) {
  const dialog = document.querySelector('dialog[open]');
  if (dialog && ev.key === 'Escape' && ev.target.type === 'search') {
    ev.preventDefault();
    dialog.close();
    return;
  }
  if (dialog || ev.altKey || ev.metaKey || ev.ctrlKey) return;
  if (
    ['SELECT', 'TEXTAREA'].includes(ev.target.tagName) ||
    (ev.target.tagName === 'INPUT' && ev.target !== $('seek'))
  )
    return;
  const key = ev.key.toLowerCase();
  if (key === 'k') {
    ev.preventDefault();
    browse();
    return;
  }
  if (key === '?') {
    $('help').click();
    return;
  }
  if (key === 'escape' && document.body.classList.contains('presenting')) {
    present();
    return;
  }
  if (!visible() && key !== ' ') return;
  if (key === ' ') {
    if (ev.target.tagName === 'BUTTON' && ev.target.matches(':focus-visible') && ev.target !== $('play')) return;
    ev.preventDefault();
    if (!ev.repeat) togglePlayback();
  } else if (key === 'arrowleft' || key === 'arrowright') {
    ev.preventDefault();
    pause();
    seek(state.t + (key === 'arrowleft' ? -1 : 1) * (ev.shiftKey ? 1 / state.hz : 1));
  } else if (key === '[' || key === ']') {
    ev.preventDefault();
    skip(key === '[' ? -1 : 1);
  } else if (key === 'c') channelPicker();
  else if (key === 'l') $('loop').click();
  else if (key === 'j') jumpDialog();
  else if (key === 'f') present();
}

function bind() {
  setupDialogs(state, { open, pause, seek, limit: channelLimit, choose: selection });
  $('play').onclick = togglePlayback;
  $('loop').onclick = () => {
    if (visible()) {
      setLoop(!loop);
      notify(loop ? 'Looping this window' : 'Loop off');
    }
  };
  $('prev').onclick = () => skip(-1);
  $('next').onclick = () => skip(1);
  $('retry').onclick = () => retryAction?.();
  $('share').onclick = copyLink;
  $('present').onclick = present;
  $('window').onchange = $('gain').onchange = rescale;
  $('filter').onclick = () => {
    const show = $('eventFilters').hidden;
    $('eventFilters').hidden = !show;
    if (show) $('eventFilter').focus();
    else {
      $('eventFilter').value = '';
      renderEvents();
    }
    $('filter').classList.toggle('active', show);
  };
  $('eventFilter').onchange = () => {
    renderEvents();
    if (shown.length && $('eventFilter').value) goEvent(shown[0]);
  };
  for (const ev of ['wheel', 'touchstart'])
    $('events').addEventListener(ev, () => (holdScrollUntil = performance.now() + 5000), { passive: true });
  $('seek').oninput = () => {
    if (!state.scan) return;
    pause();
    setLoop(false);
    const t = Number($('seek').value);
    clearTimeout(seekTimer);
    if (state.signals.ready(Math.max(0, t - state.width / 2), Math.min(state.scan.seconds, t + state.width / 2)))
      seek(t, { center: true });
    else seekTimer = setTimeout(() => seek(t, { center: true }), 110);
  };
  $('traces').onpointermove = (ev) => {
    if (visible() && ev.pointerType !== 'touch') hover(state, ev);
  };
  $('traces').onpointerleave = () => ($('hover').hidden = true);
  $('traces').onclick = (ev) => {
    if (!visible()) return;
    pause();
    let t = hover(state, ev);
    $('hover').hidden = true;
    if (ev.clientY - $('traces').getBoundingClientRect().top < state.layout.top) {
      const closest = state.scan.events.filter((e) => Math.abs(state.layout.x(e.t) - state.layout.x(t)) <= 9);
      if (closest.length) t = closest[0].t;
    }
    seek(t);
  };
  $('map').onpointermove = $('map').onclick = (ev) => {
    if (visible()) probeMap(state, ev);
  };
  $('map').onpointerleave = () => ($('mapTip').hidden = true);
  document.addEventListener('keydown', shortcut);
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) pause();
  });
  document.addEventListener('fullscreenchange', () => setStage(!!document.fullscreenElement));
  window.addEventListener('hashchange', () => open(readParams()));
  const resize = new ResizeObserver(() => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      if (visible()) redraw();
    }, 90);
  });
  resize.observe($('signal'));
  resize.observe($('scalpBox'));
  document.fonts.ready.then(() => {
    if (visible()) redraw();
  });
}

await loadIcons();
bind();
open(readParams());
