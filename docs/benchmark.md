# RiskLens model benchmark

## Results on the development split

| Model | AP ↑ | ROC-AUC ↑ | Brier ↓ | Log loss ↓ | Cases in top 5% | Of those, no prior late counts |
|---|---:|---:|---:|---:|---:|---:|
| XGBoost | 0.40334 | 0.86454 | 0.04894 | 0.17757 | 2,899.0 | 1.0 |
| XGBoost base | 0.39920 | 0.86470 | 0.04907 | 0.17780 | 2,873.0 | 2.0 |
| Random forest | 0.39578 | 0.86328 | 0.04923 | 0.17852 | 2,872.0 | 0.0 |
| Neural net | 0.38574 | 0.86064 | 0.04956 | 0.17984 | 2,871.0 | 8.0 |
| Logistic | 0.37849 | 0.85513 | 0.05033 | 0.18339 | 2,842.0 | 2.0 |
| Balanced logistic | 0.37640 | 0.85653 | 0.05054 | 0.18386 | 2,826.0 | 3.0 |
| SMOTE logistic | 0.37637 | 0.85592 | 0.05047 | 0.18364 | 2,828.0 | 4.0 |

The table pools calibrated out-of-fold predictions. Each model gets 6,000 reviews for 8,021 observed cases. Of the actual cases, 2,623 had zero recorded delays across all three fields. At the review boundary, ties are resolved in expectation by uniform random selection. Counts can therefore be fractional.

## What changed and what did not

- The six engineered inputs raised the number of detected cases from 2,873 to 2,899 at the same review budget. ROC-AUC was marginally higher without them. Different metrics reward different aspects of the ranking.
- The boosted model found one of 2,623 cases with no recorded delays at this review budget. The neural network found eight. These subgroup counts are small and descriptive. They cannot establish a dependable advantage for the neural network.
- Class weighting and SMOTE both increased raw probability error relative to plain logistic regression. Calibration reduced the weighted model’s Brier score from 0.14645 to 0.05054. The calibrated plain logistic model still achieved a slightly better 0.05033.
- Income was missing for 23,675 development records. Their case rate was 5.57%, compared with 6.96% where income was present. For the 90-day late count, the 214 records with an unknown count had a 54.67% case rate, compared with 6.60% for observed counts. This is why the model preserves a sentinel flag when imputing those fields. The contrast is descriptive.
- Among 10 raw inputs, monthly income had the largest observed two-sample KS distance, 0.00538. Its missing fraction rose by 0.076 percentage points in the unlabeled data. Neither quantity measures prediction accuracy.
- The interaction of utilization and late history had the highest mean absolute TreeSHAP contribution at 0.557 log-odds units. Utilization alone followed at 0.521. The model relies on closely related inputs, so the six-feature comparison is more informative about added performance than the importance ranking alone.

## Fold-level comparisons

| XGBoost minus | Mean AP difference | Approx. 95% interval | Paired p | Corrected p | Holm p |
|---|---:|---:|---:|---:|---:|
| Logistic | +0.02464 | [+0.01781, +0.03148] | 0.0001148 | 0.0005605 | 0.002282 |
| Balanced logistic | +0.02672 | [+0.02001, +0.03343] | 7.739e-05 | 0.0003804 | 0.002282 |
| SMOTE logistic | +0.02677 | [+0.01985, +0.03370] | 8.679e-05 | 0.0004258 | 0.002282 |
| Random forest | +0.00742 | [+0.00082, +0.01401] | 0.009417 | 0.03543 | 0.04786 |
| XGBoost base | +0.00415 | [+0.00241, +0.00588] | 0.0005712 | 0.002672 | 0.008016 |
| Neural net | +0.01734 | [+0.00376, +0.03093] | 0.006022 | 0.02393 | 0.04786 |

The differences use fold AP. Positive values favor the engineered XGBoost model. The base version uses the same boosting parameters and omits the six new inputs.

Neural network training stopped after 63, 44, 47, 58, 33 epochs across folds 1 through 5, respectively.

## What this experiment measures

Every number on the Benchmark tab comes from the 120,000 development rows. The original trained website model, threshold and 30,000-row test report remain fixed. The new study was designed after seeing the original results. Its estimates are exploratory and should be validated on a genuinely new cohort before replacing the original model.

### Data and leakage controls

1. Verify the SHA-256 digest from the [data audit](../results/data_audit.json). Recreate the original stratified 80/20 split using seed 42. Exclude the identifier and target from all model inputs.
2. Group the ten raw fields by exact profile, excluding the label. Stratify groups by whether any member is positive. Place each group into one of five outer folds. Similar records can still belong to the same person, and identical records need not share an identity.
3. For each fold, reserve 20% of the remaining groups for calibration. Approximately 64% of development rows train the estimator, 16% train the calibrator and 20% evaluate both. No validation row trains its own estimator or calibrator. Repeated profiles move together between these partitions.
4. Fit utilization and debt caps at each fit partition’s 99th percentiles. Learn medians and any scaling parameters on that partition alone. Recode zero ages and late-payment codes 96 and 98 as missing, retaining the original missingness and sentinel indicators.
5. Compute out-of-fold probabilities for every development row exactly once. Retain row-level predictions only in the ignored local directory. The optional unlabeled Kaggle file is used solely for descriptive comparisons.

### What the extra six features encode

| Feature | Definition and rationale |
|---|---|
| Total late counts | Sum across three recorded buckets. A missing bucket makes the total unknown. |
| Late buckets | Number of nonzero buckets. This distinguishes repeated events of one type from a wider range of delays. |
| Severe history | Whether a valid 90-day count is positive. |
| Utilization × late history | Capped utilization times the natural log of one plus the total late count. |
| Log income per person | Natural log of one plus monthly income divided by one plus dependents, with the division inside the logarithm. This approximates household resources. |
| Property loan share | Real-estate lines divided by open lines, left missing if the denominator is zero. |

Both XGBoost variants share the same caps, log transforms on income and debt ratio, seed, weights and hyperparameters. The base variant omits the six features. Redundant features can change tree splits and redistribute SHAP importance. These features are hypotheses tested together, without attributing their combined result to a single one.

### Models and calibration

- **Logistic regression** uses standardized features and L2 regularization. The second variant balances classes by inverse frequency. The third uses SMOTE within the fit partition only, after scaling, to achieve one minority example per two majority examples. Interpolation can create fractional indicators or counts. This variant measures the tradeoff of a common baseline.
- **Random forest** uses 100 trees with depth at most 12 and at least 15 samples per leaf.
- **XGBoost** uses 200 histogram trees of maximum depth four, learning rate 0.06, minimum child weight five, row subsampling 0.85 and the fit partition’s negative-to-positive ratio as the positive weight.
- **Neural network** uses standardized inputs and two ReLU layers with 32 and 16 units. Adam uses batches of 512. A preliminary 60-epoch ceiling triggered a convergence warning. We raised it to 150 for all neural folds before comparing quality metrics. Training stops when training loss stalls for the configured patience of five epochs, with tolerance 0.0001. This does not guarantee optimal generalization.

Each model gets the same sigmoid calibration procedure. Clip raw probabilities to the interval from 0.0000001 to 0.9999999, convert to log odds and fit a near-unregularized logistic regression on the calibration partition at its observed class prevalence. The [original study](reproduction_report.md) uses a different, five-member isotonic ensemble. Direct score comparisons across the two protocols would mix several changes.

### What the statistics can support

The main comparison uses average precision (AP). Pooled AP orders all development predictions together. A paired fold comparison averages five within-fold differences, so the two AP summaries can differ. We report ROC-AUC, Brier score and log loss separately. Reliability points summarize nonempty probability bins of width 0.1. ROC and precision–recall displays sample 151 points per series, spaced by the sum of the two rates for ROC and by recall for precision–recall. Metric calculations use all predictions.

For each of six contrasts, let d be the five fold AP differences, engineered XGBoost minus its comparator. The ordinary two-sided paired t-test assumes independent differences. Because the fitting sets overlap, we also use a [variance correction for cross-validation](https://scikit-learn.org/stable/auto_examples/model_selection/plot_grid_search_stats.html). The corrected standard error is the sample standard deviation of d times the square root of (1/5 + r), where r is the mean validation size divided by all training rows, including calibration, within each fold. Use four degrees of freedom. The 95% intervals are per comparison. Apply Holm’s step-down correction to the six corrected p-values and use 0.05 as the family-wise significance level. The ordinary paired results are included for transparency.

A single five-fold partition provides little information about variation across new samples, tuning decisions or changes in the population. The correction is approximate. A nonsignificant result does not establish equivalence. The original study’s paired bootstrap answers a different question about resampling fixed predictions.

### Interpretation and data shift

XGBoost’s built-in TreeSHAP computes contributions on 1,000 randomly sampled validation records per outer fold. The sum including the bias must match the model margin within numerical tolerance. The chart averages absolute contributions across 5,000 records. They describe raw scores before calibration. They do not measure causal effects.

The audit shows feature percentiles, missingness and Spearman correlation after sentinel cleaning, before imputation or capping. The two-sample Kolmogorov–Smirnov statistic compares observed values with the unlabeled competition data. Missingness changes are reported separately in percentage points. This file has no outcome labels or verified dates, so the comparison cannot establish future accuracy, fairness or temporal stability.

### Reproduce

Use a separate Python 3.12 environment on Linux x86-64. Put the original Kaggle files in the local data directory. The training CSV must match the original byte fingerprint, including CRLF line endings. The unlabeled CSV is optional. The sample submission is a template and never enters the analysis.

```bash
python -m pip install -r requirements-benchmark.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 python scripts/run_benchmark.py
python scripts/build_site.py
python -m http.server 8000 --directory site
```

On Windows, set the two environment variables in PowerShell and use the standard xgboost wheel of the same version if the CPU-only Linux wheel is unavailable. Small floating-point or solver differences may change rankings. Record the environment when comparing runs.

The command saves private scores to the ignored `.runs/benchmark.npz` and writes aggregate [fold scores](../results/benchmark_folds.csv) and [site data](../website/data/benchmark.json). To rebuild summaries from an unchanged private run, use `python scripts/run_benchmark.py --report-only`. Rerun training after any change to the data, splits, transformations or estimators.
