"""Round 2, items B, C and I (S2).

B: the out-of-fold maps (Task 8) were fitted on the aligned stack
   (revision/data/feature_matrix_aligned.csv, 8,883 points); Task 7
   calibration used the published matrix (data/feature_matrix.csv, 8,839).
   This script reports the six-model spatial table for the aligned stack.
C: the same table for the published stack, from task6a (not recomputed).
I: S2, per-fold results for both stacks.
5x5 blocks, seed 42, NB07 settings, scaler inside each training fold."""
import pandas as pd
from common import *

MODELS = {'Logistic Regression': FEATURES, 'Random Forest': FEATURES, 'XGBoost': FEATURES,
          'NDVI-only logistic': ['ndvi'], 'Elevation-only logistic': ['elevation'],
          'No-skill prior': FEATURES}
COLS = ['ROC_AUC', 'Precision', 'Recall', 'Specificity', 'F1', 'Brier']

am, y = load(f'{RDATA}/feature_matrix_aligned.csv')
fold, block = block_folds(am['longitude'].values, am['latitude'].values, 5, SEED)
rows = []
for k in range(5):
    tr, te = fold != k, fold == k
    for name, feats in MODELS.items():
        X = am[feats].values
        p = fit_predict(name, X[tr], y[tr], X[te])
        rows.append(dict(Model=name, Fold=k + 1, n_test=int(te.sum()), flood_share_test=100 * y[te].mean(), **metrics(y[te], p)))
pf_al = pd.DataFrame(rows)

def summarise(pf):
    s = pf.groupby('Model', sort=False)[COLS].agg(['mean', lambda v: v.std(ddof=0)])
    s.columns = [f"{a}_{'mean' if b == 'mean' else 'sd'}" for a, b in s.columns]
    return s

s_al = summarise(pf_al)
s_al.to_csv(f'{TAB}/r2_b_aligned_summary.csv')
pf_pub = pd.read_csv(f'{TAB}/task6a_per_fold.csv')
s_pub = pd.read_csv(f'{TAB}/task6a_summary.csv', index_col=0)

s2 = pd.concat([pf_pub.assign(Stack='published (8,839)'), pf_al.assign(Stack='aligned (8,883)')])
s2 = s2[['Stack', 'Model', 'Fold', 'n_test', 'flood_share_test', 'TN', 'FP', 'FN', 'TP'] + COLS]
s2.to_csv(f'{TAB}/S2_per_fold.csv', index=False)

def md_summary(s, title):
    out = [f'### {title}', '', '| Model | ' + ' | '.join(c.replace('_', '-') for c in COLS) + ' |',
           '|---|' + '---|' * len(COLS)]
    for m, r in s.iterrows():
        out.append(f'| {m} | ' + ' | '.join(f"{r[c + '_mean']:.3f} ± {r[c + '_sd']:.3f}" for c in COLS) + ' |')
    return '\n'.join(out) + '\n'

md = md_summary(s_pub, 'Published stack (data/feature_matrix.csv, 8,839 samples)') + '\n' + \
     md_summary(s_al, 'Aligned stack (revision/data/feature_matrix_aligned.csv, 8,883 samples)')
open(f'{TAB}/r2_bc_summary.md', 'w', encoding='utf8', newline='\n').write(md)
s2md = ['| Stack | Model | Fold | n | Flood % | TN | FP | FN | TP | ROC-AUC | Precision | Recall | Specificity | F1 | Brier |',
        '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
for _, r in s2.iterrows():
    s2md.append(f"| {r.Stack} | {r.Model} | {r.Fold} | {r.n_test} | {r.flood_share_test:.1f} | {r.TN} | {r.FP} | {r.FN} | {r.TP} | "
                + ' | '.join(f'{r[c]:.3f}' for c in COLS) + ' |')
open(f'{TAB}/S2_per_fold.md', 'w', encoding='utf8', newline='\n').write('\n'.join(s2md) + '\n')
print(md)
print(pf_al.groupby('Fold')[['n_test', 'flood_share_test']].first())
