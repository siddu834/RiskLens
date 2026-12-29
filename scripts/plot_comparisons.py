"""Rebuild the README figure from the exported fold comparisons, without training."""
import json
from pathlib import Path
from html import escape

ROOT = Path(__file__).resolve().parents[1]


def draw(tests):
    rows = sorted(tests, key=lambda t: t['mean'], reverse=True)
    lo = min(0, min(t['ci95'][0] for t in rows))
    hi = max(.005, max(t['ci95'][1] for t in rows))
    def x(v):
        return round(238 + 495 * (v-lo) / (hi-lo), 2)

    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1020 450" '
           'role="img" aria-labelledby="title">',
           '<title id="title">Engineered XGBoost minus each comparator in average precision</title>',
           '<rect width="1020" height="450" rx="16" fill="#0b3133"/>',
           '<g font-family="Arial, sans-serif" fill="white">']

    def text(x, y, label, size=16, color='#ecf9f4', weight=400, anchor='start'):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                   f'font-weight="{weight}" text-anchor="{anchor}">{escape(label)}</text>')

    text(34, 42, 'How much did XGBoost gain in average precision?', 26, weight=700)
    text(34, 73, 'Five paired development folds  /  120,000 records  /  Approximate 95% intervals', 17, '#98d6ca')
    text(34, 115, 'Compared with', 15, '#a7d9d0')
    text(815, 115, 'Mean gain', 15, '#a7d9d0', anchor='middle')
    text(937, 115, 'Holm p', 15, '#a7d9d0', anchor='middle')
    for i in range(5):
        value = lo + i*(hi-lo)/4
        pos = x(value)
        text(pos, 115, f'{value:.3f}', 14, '#a7d9d0', anchor='middle')
        svg.append(f'<path d="M{pos} 128V381" stroke="#396263" stroke-dasharray="4 4"/>')
    for i, row in enumerate(rows):
        y = 149+i*43
        color = '#ffbe77' if row['reference']=='XGBoost base' else '#76efd0'
        a, b = map(x, row['ci95'])
        text(34, y+6, row['reference'], 17)
        svg.append(f'<path d="M{a} {y}H{b} M{a} {y-6}v12 M{b} {y-6}v12" stroke="{color}" stroke-width="2"/>')
        svg.append(f'<circle cx="{x(row["mean"])}" cy="{y}" r="6" fill="{color}"/>')
        text(815, y+6, f'{row["mean"]:+.4f}', 17, color, 700, 'middle')
        text(937, y+6, f'{row["holm_p"]:.4f}', 17, anchor='middle')
    text(34, 418, 'Orange isolates the six engineered features. Intervals are per comparison. Holm adjusts all six tests.', 16, '#c8e3dc')
    svg.append('</g></svg>')
    (ROOT / 'figures/benchmark.svg').write_text('\n'.join(svg)+'\n', encoding='utf-8')


if __name__ == '__main__':
    draw(json.loads((ROOT / 'website/data/benchmark.json').read_text())['tests'])
