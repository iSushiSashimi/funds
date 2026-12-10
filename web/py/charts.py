"""Erzeugt die Grafiken (PNG) für den Grafik-Teil des PDFs."""
import pandas as pd, numpy as np, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import FuncFormatter, NullFormatter

TEXT, TEXT2, GRIDC, SURF = '#191919', '#666666', '#e6e6e6', '#ffffff'
CAT = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647']
GRAY = '#b8b8b8'
SEQ = ['#ffffff', '#cce3fd', '#9dc8f7', '#6aabf1', '#338ced', '#2370cd', '#1757ac', '#0e3d7e']
BLUES = LinearSegmentedColormap.from_list('blues', SEQ)
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 8, 'axes.edgecolor': GRIDC, 'axes.labelcolor': TEXT2,
                     'xtick.color': TEXT2, 'ytick.color': TEXT, 'axes.titlecolor': TEXT, 'figure.facecolor': SURF,
                     'axes.facecolor': SURF, 'savefig.facecolor': SURF, 'axes.spines.top': False, 'axes.spines.right': False})
W = 7.1  # Zoll ≈ 180 mm

def _clean(ax, xgrid=True):
    ax.spines['left'].set_visible(False); ax.spines['bottom'].set_color(GRIDC)
    ax.tick_params(axis='y', length=0)
    if xgrid: ax.grid(axis='x', color=GRIDC, linewidth=0.6); ax.set_axisbelow(True)

def stacked(path, e, isins, short, dim, order, colors_, title_x='Anteil am Fondsvermögen (%)'):
    """100-%-Balken je Fonds, Kategorien in fester Reihenfolge, Werte ab 4 % direkt beschriftet."""
    d = e[e.Dimension == dim].pivot_table(index='Fonds-ISIN', columns='Bezeichnung', values='Gewicht in %', aggfunc='sum').fillna(0)
    d = d.reindex(isins).clip(lower=0)
    cols = [c for c, _ in order]
    other = [c for c in d.columns if c not in cols]
    d['_rest'] = d[other].sum(axis=1) if other else 0
    labels = [lab for _, lab in order]
    fig, ax = plt.subplots(figsize=(W, 0.25 * len(isins) + 1.35))
    y = np.arange(len(isins))[::-1]; left = np.zeros(len(isins))
    for (c, lab), col in zip(order, colors_):
        v = d[c].values if c in d else (d['_rest'].values if c == '_rest' else np.zeros(len(isins)))
        ax.barh(y, v, left=left, color=col, height=0.66, edgecolor=SURF, linewidth=1.0, label=lab)
        for yi, l, vi in zip(y, left, v):
            if vi >= 4: ax.text(l + vi / 2, yi, f'{vi:.0f}', ha='center', va='center', fontsize=6.5,
                                color='white' if col in ('#257de0', '#008a17', '#6a4ce2') else TEXT)
        left += v
    ax.set_yticks(y); ax.set_yticklabels([short[i] for i in isins])
    ax.set_xlim(0, 100); ax.set_xlabel(title_x); _clean(ax)
    ax.legend(ncol=4, loc='lower left', bbox_to_anchor=(-0.02, 1.0), frameon=False, fontsize=7,
              handlelength=1, handleheight=1, columnspacing=1.0)
    fig.tight_layout(); fig.savefig(path, dpi=220); plt.close(fig)

def heatmap(path, mat, rows, cols, fmt='{:.0f}', vmax=None, diag_blank=False, xlabel=None, extra=1.2):
    fig, ax = plt.subplots(figsize=(W, 0.26 * len(rows) + extra))
    m = mat.copy().astype(float)
    if diag_blank: np.fill_diagonal(m, np.nan)
    vmax = vmax or np.nanmax(m)
    ax.imshow(np.where(np.isnan(m), 0, m), cmap=BLUES, vmin=0, vmax=vmax, aspect='auto')
    for i in range(m.shape[0]):
        for j in range(m.shape[1]):
            v = m[i, j]
            if np.isnan(v): ax.text(j, i, '–', ha='center', va='center', fontsize=6.5, color=TEXT2); continue
            if v < 0.5: continue
            ax.text(j, i, fmt.format(v), ha='center', va='center', fontsize=6.5, color='white' if v > 0.55 * vmax else TEXT)
    ax.set_xticks(range(len(cols))); ax.set_xticklabels(cols, rotation=35, ha='right', fontsize=7)
    ax.set_yticks(range(len(rows))); ax.set_yticklabels(rows, fontsize=7.5)
    ax.tick_params(length=0)
    for s in ax.spines.values(): s.set_visible(False)
    ax.set_xticks(np.arange(-.5, len(cols)), minor=True); ax.set_yticks(np.arange(-.5, len(rows)), minor=True)
    ax.grid(which='minor', color=SURF, linewidth=1.5); ax.tick_params(which='minor', length=0)
    if xlabel: ax.set_xlabel(xlabel)
    fig.tight_layout(); fig.savefig(path, dpi=220); plt.close(fig)

def strip(path, raw, isins, short):
    """Verteilung der Positionsgewichte je Fonds (log-Skala), Median markiert."""
    fig, ax = plt.subplots(figsize=(W, 0.29 * len(isins) + 0.8))
    rng = np.random.default_rng(7)
    for k, isin in enumerate(isins):
        w = raw[(raw.ISIN == isin) & (raw.ak != 'CASH') & (raw.w > 0)].w.values * 100
        yk = len(isins) - 1 - k
        ax.scatter(w, yk + rng.uniform(-0.28, 0.28, len(w)), s=5, color=CAT[0], alpha=0.45, linewidths=0)
        med = np.median(w)
        ax.plot([med, med], [yk - 0.36, yk + 0.36], color=TEXT, linewidth=1.6)
        ax.text(102, yk, f'{len(w)} Pos.', va='center', fontsize=6.5, color=TEXT2)
    ax.set_xscale('log'); ax.set_xlim(0.0005, 100)
    ax.set_xticks([0.001, 0.01, 0.1, 1, 10, 100]); ax.set_xticklabels(['0.001 %', '0.01 %', '0.1 %', '1 %', '10 %', '100 %'])
    ax.set_yticks(range(len(isins))[::-1]); ax.set_yticklabels([short[i] for i in isins])
    ax.set_xlabel('Gewicht der einzelnen Position (logarithmische Skala) · schwarzer Strich = Median'); _clean(ax)
    fig.tight_layout(); fig.savefig(path, dpi=220); plt.close(fig)

def hbars(path, values, labels, xlabel, fmt, log=False, color=CAT[0], xmax=None, hf=0.3):
    fig, ax = plt.subplots(figsize=(W / 2 - 0.1, hf * len(values) + 0.9))
    order = np.argsort(values); v = np.asarray(values)[order]; lab = np.asarray(labels)[order]
    y = np.arange(len(v))
    ax.barh(y, v, color=color, height=0.62)
    for yi, vi in zip(y, v): ax.text(vi * (1.08 if log else 1) + (0 if log else (xmax or v.max()) * 0.015), yi, fmt(vi), va='center', fontsize=6.5, color=TEXT)
    ax.set_yticks(y); ax.set_yticklabels(lab, fontsize=7)
    if log:
        ax.set_xscale('log'); ax.set_xlim(5, (xmax or v.max()) * 4)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f'{x:g}')); ax.xaxis.set_minor_formatter(NullFormatter())
    else: ax.set_xlim(0, (xmax or v.max()) * 1.18)
    ax.set_xlabel(xlabel); _clean(ax)
    fig.tight_layout(); fig.savefig(path, dpi=220); plt.close(fig)

def cumcurve(path, raw, isins, short, pick):
    """Konzentrationskurve: kumuliertes Gewicht der grössten N Titel für ausgewählte Fonds."""
    fig, ax = plt.subplots(figsize=(W, 2.6))
    for k, isin in enumerate(pick):
        w = np.sort(raw[(raw.ISIN == isin) & (raw.ak != 'CASH') & (raw.w > 0)].w.values)[::-1] * 100
        c = np.cumsum(w); n = np.arange(1, len(c) + 1)
        ax.plot(n, c, color=CAT[k], linewidth=2, label=short[isin])
    ax.set_xscale('log'); ax.set_xlim(1, 2000); ax.set_ylim(0, 102)
    ax.set_xticks([1, 10, 100, 1000]); ax.set_xticklabels(['1', '10', '100', '1000'])
    ax.set_xlabel('Anzahl grösste Titel (logarithmische Skala)'); ax.set_ylabel('Kumuliertes Gewicht (%)')
    ax.grid(color=GRIDC, linewidth=0.6); ax.set_axisbelow(True)
    ax.spines['left'].set_color(GRIDC); ax.spines['bottom'].set_color(GRIDC)
    ax.legend(loc='lower right', frameon=False, fontsize=7)
    fig.tight_layout(); fig.savefig(path, dpi=220); plt.close(fig)
