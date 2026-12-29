'use strict';

// Keep existing section links shareable, including links into the research notes.
const pages = {
  overview: ['overview', 'snapshot', 'question'],
  lab: ['lab'],
  thresholds: ['thresholds'],
  benchmark: ['benchmark'],
  results: ['results', 'errors', 'limits', 'conclusion'],
  data: ['data', 'preprocess', 'methods', 'evaluation', 'reproduce', 'disclosure'],
};
function openPage() {
  const target = document.getElementById(location.hash.slice(1));
  const id = target?.closest('main > section')?.id;
  const active = Object.keys(pages).find((key) => pages[key].includes(id)) || 'overview';
  for (const [key, sections] of Object.entries(pages)) {
    const link = document.querySelector('.topbar nav a[href="#' + key + '"]');
    link.setAttribute('aria-current', key === active ? 'page' : 'false');
    for (const name of sections) document.getElementById(name).hidden = key !== active;
  }
  if (id && id !== active) target.scrollIntoView({ behavior: 'instant' });
  else window.scrollTo({ top: 0, behavior: 'instant' });
}
window.addEventListener('hashchange', openPage);
openPage();
const topbar = document.querySelector('.topbar');
new ResizeObserver(() => {
  document.documentElement.style.setProperty('--offset', topbar.offsetHeight + 14 + 'px');
}).observe(topbar);

// Both controls use the same out-of-fold table and the same selected row.
function drawOverview(rows) {
  const line = (key) => rows.map((row) => [row.threshold * 500, 180 * (1 - row[key])].join(',')).join(' ');
  $('plot').innerHTML = `<svg viewBox="0 0 500 180" preserveAspectRatio="none" aria-hidden="true">
    <defs><linearGradient id="wash" x2="0" y2="1"><stop stop-color="#62e8bf" stop-opacity=".26"/><stop offset="1" stop-color="#62e8bf" stop-opacity=".02"/></linearGradient></defs>
    <path d="M0 0H500M0 45H500M0 90H500M0 135H500M0 180H500M0 0V180M125 0V180M250 0V180M375 0V180M500 0V180" stroke="#355556" stroke-dasharray="3 4"/>
    <polygon points="0,180 ${line('recall')} 500,180" fill="url(#wash)"/>
    <polyline points="${line('recall')}" fill="none" stroke="#76efd0" stroke-width="3"/>
    <polyline points="${line('precision')}" fill="none" stroke="#ffbe77" stroke-width="3"/>
    <g id="cursor"><path d="M0 0V180" stroke="white" stroke-dasharray="4 3"/>
    <circle id="dotR" r="5" fill="#76efd0" stroke="#092f31" stroke-width="2"/>
    <circle id="dotP" r="5" fill="#ffbe77" stroke="#092f31" stroke-width="2"/></g>
    </svg><span>100%</span><span>50%</span><span>0%</span>`;
  $('scopeCut').disabled = false;
  $('export').disabled = false;
  $('scopeCut').oninput = () => selectCut(Number($('scopeCut').value) / 100);
  $('plot').onclick = (event) => {
    const box = $('plot').getBoundingClientRect();
    selectCut(Math.round((100 * (event.clientX - box.left)) / box.width) / 100);
  };
  $('export').onclick = () => {
    const keys = ['threshold', 'tp', 'fp', 'fn', 'tn', 'precision', 'recall', 'f1_score', 'flag_rate'];
    const lines = ['development_oof,' + keys.join(',')];
    for (const [name, cut] of [
      ['original', 0.23],
      ['selected', Number($('thresholdSlider').value)],
    ]) {
      const row = rows.find((r) => r.threshold === cut);
      lines.push([name, ...keys.map((k) => row[k])].join(','));
    }
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([lines.join('\r\n') + '\r\n'], { type: 'text/csv' }));
    a.download = 'risklens-development.csv';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
}
function selectCut(value) {
  $('thresholdSlider').value = value;
  updateMetrics();
}
function showOverview(row, baseline) {
  const x = Math.round(row.threshold * 100);
  $('cutValue').textContent = x + '%';
  $('scopeCut').value = x;
  $('scopeCut').setAttribute('aria-valuetext', x + '%');
  $('cursor').setAttribute('transform', 'translate(' + x * 5 + ',0)');
  $('dotR').setAttribute('cy', 180 * (1 - row.recall));
  $('dotP').setAttribute('cy', 180 * (1 - row.precision));
  $('heroRecall').textContent = pct(row.recall);
  $('heroPrecision').textContent = row.tp + row.fp ? pct(row.precision) : '—';
  $('plot').setAttribute(
    'aria-label',
    'At ' + x + '% the recall is ' + pct(row.recall) + ' and precision is ' + $('heroPrecision').textContent,
  );
  $('scopeResult').textContent =
    num(row.tp) + ' of ' + num(row.tp + row.fn) + ' cases caught · ' + num(row.fp) + ' false alarms';
  const difference = (n, noun) =>
    n === 0 ? 'the same number of ' + noun : num(Math.abs(n)) + (n > 0 ? ' more ' : ' fewer ') + noun;
  $('versus').textContent =
    row === baseline
      ? 'At the original 23% cutoff, ' +
        num(row.tp + row.fp) +
        ' of 120,000 development records are flagged. Change the cutoff to compare.'
      : 'Compared with 23%, this catches ' +
        difference(row.tp - baseline.tp, 'cases') +
        ' and produces ' +
        difference(row.fp - baseline.fp, 'false alarms') +
        '.';
  document
    .querySelectorAll('[data-threshold]')
    .forEach((b) => b.setAttribute('aria-pressed', String(Number(b.dataset.threshold) === row.threshold)));
}

function syncDial() {
  const raw = $(fields[0][0]).value;
  $('utilDial').value = Math.round(Number(raw) * 100);
  $('utilValue').textContent =
    raw === '' ? '—' : pct(Number(raw), 0) + (raw > 2 ? ' (above slider range)' : '');
}
function setupLab() {
  $('utilDial').oninput = () => applyField(0, Number($('utilDial').value) / 100);
  $(fields[0][0]).addEventListener('input', syncDial);
  $('vary').onchange = showSensitivity;
  $('clear').onclick = () => {
    savedScenario = null;
    $('restore').hidden = $('clear').hidden = true;
    $('comparison').textContent = 'Keep one estimate, change an input and compare the two.';
    if (!$('saveScenario').disabled) $('saveScenario').focus();
  };
  $('restore').onclick = () => {
    for (const [key] of fields) $(key).value = savedScenario.input[key] ?? '';
    $('profileForm').dispatchEvent(new Event('input'));
    syncDial();
    estimate();
  };
}
function applyField(index, value) {
  const input = $(fields[index][0]);
  input.value = value;
  input.dispatchEvent(new Event('input', { bubbles: true }));
  estimate();
}
function showSensitivity() {
  if (!lastPrediction) return;
  const { input, probability } = lastPrediction;
  const index = Number($('vary').value);
  const key = fields[index][0];
  const counts = key.includes('Days');
  const format = (n) => (counts ? String(n) : pct(n, 0));
  const steps = counts ? [0, 1, 2, 3, 4, 5] : [0, 0.25, 0.5, 0.75, 1, 1.25];
  const options = Array.from(new Set([...steps, input[key]])).sort((a, b) => a - b);
  $('sweepText').textContent =
    'Current estimate ' + pct(probability) + '. Differences are in percentage points (pp).';
  const group = $('sweep');
  group.replaceChildren();
  for (const n of options) {
    const score = n === input[key] ? probability : RiskLens.predict(model, { ...input, [key]: n });
    const delta = (score - probability) * 100;
    const button = document.createElement('button');
    button.type = 'button';
    button.setAttribute('aria-pressed', String(n === input[key]));
    const label = counts && (n === 96 || n === 98) ? 'Unknown' : format(n);
    button.innerHTML = `<span>${label}</span><i><b style="width:${100 * score}%"></b></i><strong>${pct(score)}</strong><span>${n === input[key] ? 'Current' : (delta > 0 ? '+' : '') + delta.toFixed(1) + ' pp'}</span>`;
    button.onclick = () => {
      applyField(index, n);
      group.querySelector('[aria-pressed="true"]')?.focus({ preventScroll: true });
    };
    group.append(button);
  }
  $('sensitivity').hidden = false;
}
