'use strict';

function showResearch(data) {
  const { models, tests } = data;
  const digits = (v) => v.toFixed(4);
  const signed = (v) => (v > 0 ? '+' : '') + digits(v);
  const pValue = (v) => (v < 0.0001 ? '<0.0001' : digits(v));
  const names = {
    total_late: 'Total late counts',
    late_buckets: 'Late payment buckets',
    severe_history: 'Prior severe delay',
    utilization_x_late: 'Utilization × log late count',
    log_income_per_person: 'Log income per person',
    property_share: 'Property loan share',
    late_payment_sentinel: 'Unknown late history',
  };
  for (const [key, label] of fields) {
    names[key] = label;
    names['missingindicator_' + key] = label + ' missing';
  }
  const select = $('opponent');
  for (const row of tests) select.add(new Option(row.reference, row.reference));
  select.value = 'Neural net';
  const sorted = Object.entries(models).sort((a, b) => b[1].calibrated.ap - a[1].calibrated.ap);
  for (const [name, entry] of sorted) {
    const m = entry.calibrated;
    addRow('modelBoard', [
      name,
      ...[m.ap, m.roc, m.brier, m.log_loss].map(digits),
      num(entry.top_5_caught),
      num(entry.no_late_caught),
    ]);
    addRow('calTable', [name, digits(entry.raw.brier), digits(m.brier)]);
  }
  $('budgetNote').textContent =
    'There were ' +
    num(data.positives) +
    ' actual cases, including ' +
    num(data.no_late_positives) +
    ' with all three late counts at zero. Counts use expected values for random tie breaking at the 5% cutoff.';
  const max = Math.max(...Object.values(data.shap));
  for (const [feature, value] of Object.entries(data.shap).slice(0, 8)) {
    const row = document.createElement('div');
    const label = document.createElement('span');
    label.textContent = names[feature] || feature;
    const track = document.createElement('i');
    const bar = document.createElement('b');
    bar.style.width = pct(value / max);
    track.append(bar);
    row.append(label, track, value.toFixed(3));
    $('shapRanks').append(row);
  }
  $('auditNote').textContent = data.external_n
    ? 'Development vs. ' +
      num(data.external_n) +
      ' unlabeled records. Missingness change is in percentage points.'
    : 'The optional unlabeled file was unavailable.';
  for (const row of data.audit) {
    addRow('researchAudit', [
      names[row.feature],
      num(row.missing),
      row.rate_missing == null ? '—' : pct(row.rate_missing, 2),
      pct(row.rate_observed, 2),
      num(row.p01),
      num(row.median),
      num(row.p99),
      digits(row.spearman),
      row.ks == null ? '—' : digits(row.ks),
      row.missing_delta_pp == null ? '—' : row.missing_delta_pp.toFixed(2),
    ]);
  }

  let mode = 'pr';
  function refresh() {
    const name = select.value;
    const t = tests.find((row) => row.reference === name);
    $('apGain').textContent = signed(t.mean);
    $('foldDiffs').replaceChildren();
    t.differences.forEach((n, i) => {
      const item = document.createElement('div');
      const value = document.createElement('strong');
      value.textContent = signed(n);
      item.append('Fold ' + (i + 1), value);
      $('foldDiffs').append(item);
    });
    $('intervalText').textContent =
      'Approximate 95% interval from ' + signed(t.ci95[0]) + ' to ' + signed(t.ci95[1]) + '.';
    $('testInterpretation').textContent =
      (t.holm_p < 0.05
        ? 'The adjusted comparison favors ' + (t.mean > 0 ? 'XGBoost' : name) + '.'
        : 'The adjusted comparison is inconclusive. The models could still differ.') +
      ' Adjusted p-value ' +
      pValue(t.holm_p) +
      '.';
    $('pValues').textContent =
      'XGBoost vs. ' +
      name +
      ' · Paired p ' +
      pValue(t.paired_p) +
      ' · Corrected p ' +
      pValue(t.corrected_p) +
      ' · Holm-adjusted p ' +
      pValue(t.holm_p) +
      '.';
    $('curveKey').textContent = name;
    for (const row of $('modelBoard').rows)
      row.classList.toggle('highlight', [name, 'XGBoost'].includes(row.cells[0].textContent));
    const [xlabel, ylabel, help] = {
      pr: [
        'Recall',
        'Precision',
        'The dotted line is the development case rate. The chart samples 151 points per model. AP uses all predictions.',
      ],
      roc: [
        'False positive rate',
        'True positive rate',
        'The dotted line represents random ranking. The chart samples 151 points per model. ROC-AUC uses all predictions.',
      ],
      bins: [
        'Predicted probability',
        'Observed rate',
        'Points show nonempty ten-percentage-point bins. The dotted diagonal indicates exact calibration. Sparse high-score bins are less stable.',
      ],
    }[mode];
    $('curveHelp').textContent = help;
    const x = (v) => 54 + 415 * v,
      y = (v) => 268 - 245 * v;
    let svg = '<svg viewBox="0 0 500 325" aria-hidden="true">';
    for (let i = 0; i <= 4; i++) {
      const v = i / 4;
      svg += `<path d="M54 ${y(v)}H469 M${x(v)} 23V268" stroke="#d9e4de"/>
      <text x="${x(v)}" y="290" text-anchor="middle">${pct(v, 0)}</text>
      <text x="46" y="${y(v) + 4}" text-anchor="end">${pct(v, 0)}</text>`;
    }
    const rate = data.positives / data.records;
    svg += `<path d="M54 ${y(mode === 'pr' ? rate : 0)} L469 ${y(mode === 'pr' ? rate : 1)}" stroke="#4f6d6b" stroke-dasharray="3 4"/>
    <text x="260" y="317" text-anchor="middle">${xlabel}</text><text transform="translate(0 145) rotate(-90)" text-anchor="middle">${ylabel}</text>`;
    for (const [i, key] of ['XGBoost', name].entries()) {
      const points = models[key][mode],
        color = i ? '#c15823' : '#066957';
      svg += `<polyline points="${points.map(([a, b]) => x(a) + ',' + y(b)).join(' ')}" fill="none" stroke="${color}" stroke-width="2.8" stroke-dasharray="${i ? '7 4' : 'none'}"/>`;
      if (mode === 'bins')
        for (const [a, b, n] of points)
          svg += `<circle cx="${x(a)}" cy="${y(b)}" r="5" fill="${color}" stroke="white"><title>${num(n)} records · predicted ${pct(a)} · observed ${pct(b)}</title></circle>`;
    }
    $('benchPlot').innerHTML = svg + '</svg>';
    $('benchPlot').setAttribute(
      'aria-label',
      ylabel + ' against ' + xlabel + ' for XGBoost and ' + name + '. ' + help,
    );
  }
  select.addEventListener('change', refresh);
  const controls = document.querySelectorAll('[data-curve]');
  controls.forEach((b) =>
    b.addEventListener('click', () => {
      mode = b.dataset.curve;
      controls.forEach((other) => other.setAttribute('aria-pressed', String(other === b)));
      refresh();
    }),
  );
  refresh();
  $('researchBody').hidden = false;
  $('researchStatus').hidden = true;
}
getJSON('data/benchmark.json')
  .then(showResearch)
  .catch((error) => {
    $('researchStatus').textContent = 'Could not load the model comparison. ' + error.message;
  });
