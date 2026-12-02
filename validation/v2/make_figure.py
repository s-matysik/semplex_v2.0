"""Figure 1 of the SEMplex 2.0 update article. Reads agreement_v2.json, mc_fiml.json and mc_ladder.json from validation/v2/results and
writes fig_validation.pdf (vector) and fig_validation.png (300 dpi) there.    python validation/v2/make_figure.py <repository root>"""
import json, os, sys
import numpy as np
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt

REPO = sys.argv[1] if len(sys.argv) > 1 else '.'
R = os.path.join(REPO, 'validation', 'v2', 'results')
OUT = R
agr = json.load(open(os.path.join(R, 'agreement_v2.json'), encoding='utf-8'))
mcf = json.load(open(os.path.join(R, 'mc_fiml.json'), encoding='utf-8'))
S_ = json.load(open(os.path.join(R, 'mc_ladder.json')))['summary']
BLUE, ORANGE, GREY = '#0072B2', '#D55E00', '#7a7a7a'   # blue and vermillion (colour-blind safe, enough contrast in print)
plt.rcParams.update({'font.size': 8, 'axes.labelsize': 8, 'axes.titlesize': 8, 'xtick.labelsize': 6.5, 'ytick.labelsize': 6.5,
                     'legend.fontsize': 7, 'axes.spines.top': False, 'axes.spines.right': False, 'font.family': 'DejaVu Sans', 'axes.linewidth': 0.7})
fig, axs = plt.subplots(2, 2, figsize=(7.4, 6.0), gridspec_kw={'width_ratios': [1.05, 0.95]})
def letter(ax, t): ax.text(-0.02, 1.12, t, transform=ax.transAxes, fontsize=10, fontweight='bold', va='bottom', ha='right')

# (a) agreement with lavaan
ax = axs[0, 0]
cats = agr['by_category']
short = {'Fit statistics and indices': 'Fit statistics', 'Degrees of freedom and parameter counts': 'df and parameter counts',
         'Unstandardized estimates (incl. intercepts, latent means)': 'Estimates', 'Standard errors': 'Standard errors',
         'Standardized estimates': 'Standardized estimates', 'Chi-square difference tests (scaled for MLM and MLR)': 'Chi-square difference tests',
         'Latent means of groups 2 and 3': 'Latent means', 'Score tests for releasing constraints (lavTestScore)': 'Score tests (complete data)'}
y = np.arange(len(cats))[::-1]
mx = [max(c['max_d'], 1e-13) for c in cats]; md = [max(c['median_d'], 1e-13) for c in cats]
ax.axvline(1e-4, color=GREY, lw=0.8, ls=(0, (4, 3)))
for yi, a, b in zip(y, mx, md): ax.plot([b, a], [yi, yi], color=GREY, lw=0.6, zorder=1)
ax.scatter(md, y, s=16, facecolor='white', edgecolor=BLUE, lw=1.0, zorder=3, label='median')
ax.scatter(mx, y, s=18, color=BLUE, zorder=4, label='maximum')
ax.set_yticks(y); ax.set_yticklabels([f"{short[c['category']]} ({c['n']:,})" for c in cats])
ax.set_xscale('log'); ax.set_xlim(3e-14, 1e-3)
ax.set_xticks([1e-12, 1e-9, 1e-6, 1e-3]); ax.set_xticklabels(['$10^{-12}$', '$10^{-9}$', '$10^{-6}$', '$10^{-3}$'])
ax.set_xlabel('Normalized difference from lavaan 0.7.2')
ax.text(1.2e-4, len(cats) - 0.4, 'acceptance\nthreshold', fontsize=6, color=GREY, va='top')
ax.text(2.5e-13, y[1] + 0.02, 'exact match (difference 0)', fontsize=6.5, color=BLUE, va='center', ha='left')
ax.legend(frameon=False, loc='lower left', bbox_to_anchor=(0.0, -0.03), handletextpad=0.2)
ax.set_title('Agreement with lavaan, 8,214 quantities', loc='left', fontsize=8, pad=8)
ax.margins(y=0.06); letter(ax, 'a')

# (b) FIML Monte Carlo
ax = axs[0, 1]
tb = mcf['table']
conds = [('MCAR', 0.15, 'MCAR\n15%'), ('MCAR', 0.4, 'MCAR\n40%'), ('MAR', 0.15, 'MAR\n15%'), ('MAR', 0.4, 'MAR\n40%')]
get = lambda mech, rate, meth: [r for r in tb if r['mechanism'] == mech and abs(r['missing_rate'] - rate) < 1e-9 and r['method'] == meth][0]
ref = [r for r in tb if r['method'] == 'complete'][0]
xs = np.arange(4)
lw = [get(m, r, 'listwise')['bias_pct'] for m, r, _ in conds]; fm = [get(m, r, 'fiml')['bias_pct'] for m, r, _ in conds]
ax.axhline(ref['bias_pct'], color=GREY, lw=0.8, ls=(0, (4, 3)))
ax.text(3.45, ref['bias_pct'] + 0.8, 'complete data', fontsize=6, color=GREY, ha='right', va='bottom')
ax.scatter(xs - 0.1, lw, s=22, color=ORANGE, zorder=3, label='listwise deletion')
ax.scatter(xs + 0.1, fm, s=22, color=BLUE, marker='D', zorder=3, label='FIML')
for x_, v in zip(xs - 0.1, lw):
    if v < -5: ax.text(x_ - 0.12, v, f'{v:.0f}%', fontsize=6.5, color=ORANGE, ha='right', va='center')
ax.set_xticks(xs); ax.set_xticklabels([c[2] for c in conds]); ax.set_xlim(-0.6, 3.5); ax.set_ylim(-25, 3)
ax.set_ylabel('Relative bias of the standardized path (%)')
ax.legend(frameon=False, loc='lower left', handletextpad=0.2, bbox_to_anchor=(0.0, 0.0))
ax.set_title('Bias in the estimated structural path', loc='left', fontsize=8, pad=8)
ax.margins(y=0.04); letter(ax, 'b')

# (c) Type I error and power
ax = axs[1, 0]
rows = [('A', 'no difference, 200+200', 'scalar'), ('B', 'no difference, 300+100', 'scalar'), ('C', 'no difference, 100+100', 'scalar'),
        ('D', 'one loading, 200+200', 'metric'), ('G', 'one loading, 400+400', 'metric'),
        ('E', 'one intercept, 200+200', 'scalar'), ('F', 'one intercept, 400+400', 'scalar')]
yy = np.arange(len(rows))[::-1]
rej = [S_[k][lv]['reject_05'] for k, _, lv in rows]; flg = [S_[k][lv]['flag_cfi'] for k, _, lv in rows]
ax.axvline(0.05, color=GREY, lw=0.8, ls=(0, (4, 3))); ax.axhline(3.5, color='#dddddd', lw=0.7)
ax.scatter(rej, yy + 0.12, s=22, color=BLUE, zorder=3, label='scaled $\\Delta\\chi^2$, $p<.05$')
ax.scatter(flg, yy - 0.12, s=24, facecolor='white', edgecolor=ORANGE, marker='D', lw=1.1, zorder=3, label='$\\Delta$CFI $\\leq -.010$')
ax.set_yticks(yy); ax.set_yticklabels([r[1] for r in rows], fontsize=6.5)
ax.set_xlim(-0.03, 1.05); ax.set_xlabel('Proportion of 500 replications'); ax.margins(y=0.06)
ax.legend(frameon=False, loc='upper right', bbox_to_anchor=(1.02, 1.02), handletextpad=0.2)
ax.set_title('Type I error and power of the invariance steps', loc='left', fontsize=8, pad=8); letter(ax, 'c')

# (d) score-test rank
ax = axs[1, 1]
rec = [('D', 'loading, 200+200'), ('G', 'loading, 400+400'), ('E', 'intercept, 200+200'), ('F', 'intercept, 400+400')]
yy = np.arange(len(rec))[::-1]
t1 = [S_[k]['top1'] for k, _ in rec]; t3 = [S_[k]['top3'] for k, _ in rec]
for y_, a, b in zip(yy, t1, t3): ax.plot([a, b], [y_, y_], color=GREY, lw=0.8, zorder=1)
ax.scatter(t1, yy, s=26, color=BLUE, zorder=3, label='ranked first')
ax.scatter(t3, yy, s=24, facecolor='white', edgecolor=BLUE, lw=1.1, zorder=3, label='in the top three')
for y_, a, b_ in zip(yy, t1, t3):
    ax.text(a, y_ + 0.2, f'{a:.3f}'.lstrip('0'), fontsize=6.5, color=BLUE, ha='center', va='bottom')
    ax.text(b_ + 0.006, y_ - 0.2, f'{b_:.3f}'.lstrip('0') if b_ < 1 else '1.000', fontsize=6.5, color=BLUE, ha='left', va='top')
ax.set_yticks(yy); ax.set_yticklabels([r[1] for r in rec], fontsize=6.5); ax.set_xlim(0.6, 1.06); ax.set_ylim(-0.7, 3.7)
ax.set_xlabel('Share of 500 replications')
ax.legend(frameon=False, loc='lower left', bbox_to_anchor=(0.0, -0.02), handletextpad=0.2)
ax.set_title('Score-test rank of the difference', loc='left', fontsize=8, pad=8); letter(ax, 'd')

fig.tight_layout(h_pad=1.8, w_pad=1.4)
fig.savefig(os.path.join(OUT, 'fig_validation.png'), dpi=300); fig.savefig(os.path.join(OUT, 'fig_validation.pdf'))
print('saved')
