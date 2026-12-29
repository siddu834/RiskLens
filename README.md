# RiskLens

**How many serious delinquencies does a model miss even when its ROC-AUC reaches 0.8694?**

On 30,000 held-out records, the calibrated XGBoost model caught **994 of 2,005 cases** at the original 23% threshold. It missed 1,011 and raised 1,443 false alarms. Of the misses, 626 had no recorded late payments. These results describe a historical benchmark and cannot establish who should receive credit.

[Open RiskLens](https://siddu834.github.io/RiskLens/) · [Prediction lab](https://siddu834.github.io/RiskLens/#lab) · [Threshold explorer](https://siddu834.github.io/RiskLens/#thresholds) · [Test evidence](results/final_test_metrics.json) · [Reproduction report](docs/reproduction_report.md)

## Which model earns its complexity?

The expanded study compares **seven model variants on five matched folds**, keeping identical profiles together and calibrating on separate rows. The original course evaluation above remains fixed. The new benchmark uses only the 120,000 development records.

| Model | Pooled average precision | ROC-AUC | Brier score ↓ | Cases detected in 6,000 reviews |
|---|---:|---:|---:|---:|
| XGBoost with six added features | **0.40334** | 0.86454 | **0.04894** | **2,899** |
| XGBoost without those features | 0.39920 | **0.86470** | 0.04907 | 2,873 |
| Random forest | 0.39578 | 0.86328 | 0.04923 | 2,872 |
| Neural network (32 → 16) | 0.38574 | 0.86064 | 0.04956 | 2,871 |
| Logistic regression | 0.37849 | 0.85513 | 0.05033 | 2,842 |
| Class-weighted logistic regression | 0.37640 | 0.85653 | 0.05054 | 2,826 |
| SMOTE + logistic regression | 0.37637 | 0.85592 | 0.05047 | 2,828 |

![Paired average precision differences with 95% intervals across five folds](figures/benchmark.svg)

**The extra features helped modestly.** Adding six credit-history and household features improved mean fold AP by 0.00415 (approximate 95% interval 0.00241–0.00588, Holm-adjusted p = 0.0080). This translated to 26 additional detected cases in the top 5% of scores. ROC-AUC decreased slightly. The tests are exploratory because training sets overlap and there are only five folds.

**The largest limitation remains.** Of 2,623 development cases with all prior late counts at zero, engineered XGBoost caught only one at that budget. The neural network caught eight. None of the seven approaches recovered many of those cases. This motivates looking for better early-warning inputs before deploying a more complex model.

[Read the experiment and limitations](docs/benchmark.md) · [Compare fold scores](results/benchmark_folds.csv) · [Inspect feature engineering](src/benchmark.py) · [Check the statistical tests](src/research_report.py)

## Try the experiment

1. Open the overview and move the threshold from **23% to 10%**. On 120,000 development records, this catches **1,504 additional cases** and creates **8,743 additional false alarms**. Open Thresholds to download both rows as a CSV. The original test results stay fixed.
2. In the prediction lab, select **Recent missed payments** and **Keep as comparison**. Under Profile sensitivity, vary the number of 90-day late payments. Select a bar to apply that change and choose **Restore** to return to the original inputs.
3. In Benchmark, change the comparator from Neural net to XGBoost base to isolate the effect of the six features. Switch between precision–recall, ROC and calibration.
4. In Results, compare the two calibrated models under the same review budget. Then inspect recall by repayment history on the held-out test set.

The prediction lab runs five calibrated XGBoost models in your browser. It uses fictional profiles, keeps comparisons in memory and sends no inputs to a server. The sensitivity chart reruns the model for each value. It cannot establish causal effects.

## Run the website locally

The checked-in exports are enough for the website. From the repository root, run the following with Python 3.10 or newer.

```bash
python scripts/build_site.py
python -m http.server 8000 --directory site
```

Open [localhost:8000](http://localhost:8000/). The build writes to the ignored `site/` directory and leaves source exports unchanged. For full training, use the pinned Python environment below.

## Reproduce the extended benchmark

Use Python 3.12 on Linux in a separate environment. Download the original [Kaggle files](https://www.kaggle.com/competitions/GiveMeSomeCredit/data) under the competition terms. Place `cs-training.csv` in `data/` and include `cs-test.csv` for the optional feature-shift audit. The sample submission is never used as ground truth.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-benchmark.txt
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 python scripts/run_benchmark.py
python scripts/build_site.py
```

This produces aggregate curves, calibration bins, TreeSHAP rankings, paired tests, fold scores and the figure above. The raw data and individual out-of-fold predictions stay out of Git. See [the benchmark guide](docs/benchmark.md) for how to interpret the outputs.

## Original study design

We compare logistic regression, random forest and XGBoost on development folds and evaluate a frozen, isotonic-calibrated ensemble on a separate holdout. The target is serious delinquency (90 days past due or worse) within two years.

## Dataset

The project uses the Kaggle **Give Me Some Credit** dataset.

- Target variable: `SeriousDlqin2yrs`
- Development samples: 120,000
- Held-out test samples: 30,000
- Split: 80/20, stratified on the target, `RANDOM_SEED=42`
- Shuffled five-fold CV, randomized search and stochastic models use seed 42. The inner calibration `cv=5` is deterministic and unshuffled; it has no random seed to set.
- Input features: 10
- Default rate: approximately 6.68%

The dataset is not included in this repository. Obtain `cs-training.csv` and `Data Dictionary.xls` from the [Give Me Some Credit competition](https://www.kaggle.com/competitions/GiveMeSomeCredit/data), subject to its access terms. Put both files in a new `data/` directory. `dev.csv` and `test.csv` are generated locally by notebook 00; the latter is this project's holdout, not Kaggle's unlabeled competition test file.

## Machine Learning Workflow

1. Dataset preparation and stratified train-test splitting.
2. Exploratory data analysis (EDA).
3. Missing-value and anomalous-value handling.
4. Data preprocessing and feature transformation.
5. Baseline model development.
6. Model comparison and hyperparameter tuning.
7. Probability calibration using isotonic regression.
8. Classification threshold analysis.
9. Final evaluation on the locked test set.
10. Error analysis and SHAP-based model explanations.

## Final Model Performance

The reported model is the original frozen XGBoost configuration with isotonic probability calibration. The rerun search selected a different development-CV winner; it is reported separately and was not substituted into the final evaluation.

| Metric | Test Result |
|---|---:|
| ROC-AUC | 0.8694 |
| PR-AUC | 0.4045 |
| Brier Score | 0.0487 |
| Precision | 0.4079 |
| Recall | 0.4958 |
| F1 Score | 0.4475 |

The classification metrics use a threshold of **0.23**, selected for development out-of-fold F1 in the original experiment. The rerun optimum is 0.22; 0.23 is retained for the fixed-model test comparison. The alternative **0.09** threshold minimizes an illustrative cost of `50,000 * FN + 5,000 * FP`; it is not the reporting threshold or a validated lending policy.

**Metric definition:** the reported PR-AUC is scikit-learn **average precision**. The numbers above describe a reproduction of the original fixed final-model configuration. The original recorded results are preserved in `results/original_final_test_metrics.json`. Small differences remain between runs; see [the reproduction report](docs/reproduction_report.md). No test-driven parameter or threshold changes were made.

The locked test set was reserved for final evaluation rather than model tuning.

## What the results support

Development average precision was 0.3828 for balanced logistic regression, 0.3863 for random forest, and 0.4013 for the rerun XGBoost search winner: an absolute gain of 0.0185 over logistic regression. These selection-influenced CV scores are not a significance test. Isotonic calibration improved the original fixed XGBoost model's OOF Brier score from 0.13948 to 0.04906. Its separate final test average precision was 0.4045. The subsequent paired development comparison evaluated isotonic-calibrated logistic regression (AP 0.37984, Brier 0.04983) against the fixed calibrated XGBoost model (AP 0.39907, Brier 0.04904). This follow-up used development predictions after the original final evaluation and did not select a replacement final model. At threshold 0.23 the final model misses 1,011 positive cases and produces 1,443 false alarms, so strong accuracy alone would obscure important errors.

## Explainability

SHAP (SHapley Additive exPlanations) was used to investigate a separately fitted **uncalibrated XGBoost model**. Its plots explain raw margin (log-odds), not the final calibrated ensemble probability. False-positive and false-negative labels identify errors of the final classifier; the separately explained model may classify those examples differently.

The analysis includes:
- Global feature importance.
- False-negative prediction investigation.
- False-positive prediction investigation.

## Browser inference and validation

Each of the five models uses its own fold-specific preprocessing and isotonic calibration. The original validation compared JavaScript with Python on 200 synthetic profiles and 30,000 held-out rows. The maximum probability difference was below 0.00002 (0.002 percentage points). All held-out classifications agreed at 0.23. The repository includes the synthetic test fixtures. Private row-level checks require local data.

The threshold chart and CSV use development out-of-fold predictions. Profile estimates use the frozen ensemble fitted on development data. Changing the explorer cutoff leaves both the lab reference threshold and the final test report at 0.23.

## Reproduce the original notebook analysis

Use Python 3.13. From the repository root:

```bash
python -m venv .venv
```

Activate the environment with `.venv\Scripts\Activate.ps1` on Windows PowerShell or `source .venv/bin/activate` on macOS/Linux, then:

```bash
python -m pip install -r requirements.txt
python -m jupyterlab
```

Create `data/` and add the two source files described above. Open notebooks in JupyterLab and execute them in filename order, **00 through 08**, each with its working directory set to `notebooks/`. Restart the kernel and run all cells rather than relying on variables from an earlier session. Notebook 01 uses `xlrd` to read the `.xls` dictionary.

| Notebook | Purpose / outputs |
|---|---|
| 00 | Deterministic stratified split; `data/dev.csv`, `data/test.csv` |
| 01-02 | Development-only EDA and preprocessing checks |
| 03-04 | Baselines, imbalance experiments and 20-trial XGBoost search |
| 05 | Calibration comparisons and out-of-fold calibration figure |
| 06 | Development out-of-fold predictions and website JSON exports |
| 07 | Fixed final-test evaluation, computed metric JSON, error records |
| 08 | Error inspection and separately fitted base-model SHAP figures |

Training time depends on hardware. The search performs 100 candidate-fold fits plus refitting; calibrated out-of-fold experiments add many fits. The previous all-notebook run took about 19 minutes of notebook execution on the validation machine; this is an observation, not a hardware-independent runtime guarantee. Model and CV parallelism defaults to two workers; set `RISKLENS_N_JOBS` to a positive integer before starting Jupyter to change it. Avoid running several training notebooks concurrently. On memory-constrained machines, also set `OPENBLAS_NUM_THREADS=1` and `OMP_NUM_THREADS=2` before starting Python.

The notebooks export the baseline and model comparison CSVs. Markdown interpretations still need review when experiments change. Do not choose new models or thresholds based on the held-out test results.

For unattended execution with the active Python environment:

```bash
python scripts/reproduce.py
python scripts/audit_data.py
```

Executed notebooks and timings are saved under `.runs/` (excluded from Git). To check only the fixed final evaluation after preparing the split, use `python scripts/reproduce.py --notebooks 00 02 07`. Full execution overwrites generated metrics and figures; retain previous results before comparing runs.

**Verification scope (17 November 2026):** We cloned the public repository into a clean directory, installed the documented dependencies in a fresh Python 3.13 environment and ran all nine notebooks from the original data files. All notebook cells completed without error. The final metrics, threshold data, calibration summaries and follow-up analyses matched the published results. Seven regression tests and the 200-profile browser parity check passed. The execution record and environment are linked in [the reproduction report](docs/reproduction_report.md).

To reproduce the prediction lab and aggregate error audit directly, without launching a notebook kernel:

```bash
python scripts/export_browser_model.py
node tests/test_browser.cjs
node tests/test_browser.cjs .runs/browser_test_private.json
python scripts/build_site.py
```

The exporter creates the seed-42 split from the source CSV, fits only on development data, checks frozen test metrics, and writes `website/data/model.json`, its 15 small tree parts under `website/data/model/`, `evidence.json`, and synthetic test fixtures. Actual row-level parity inputs stay under ignored `.runs/`; never publish them. Node.js 22 or newer is needed only for the JavaScript parity test, not to serve the static website.

## Automated Checks

The lightweight checks do not require the private/local dataset or a model-training run:

```bash
python -m pip install -r requirements-checks.txt
python -m pytest -q
node tests/test_browser.cjs
python scripts/build_site.py
```

For an optional end-to-end check after building, install Playwright and its Chromium browser in your development environment.

```bash
python -m pip install playwright
python -m playwright install chromium
python tests/check_site.py
```

This checks the model comparison charts, threshold synchronization, CSV contents, scenario restore, invalid inputs and navigation at four screen widths.

The lightweight checks cover sentinel handling, missing values, training-only capping, prediction shape, metric arithmetic, strict JSON, and packaged website assets. GitHub Actions runs these checks on pushes and pull requests. They are smoke/regression checks, not proof of predictive quality.

The Pages workflow publishes the generated `site/` directory, including figures. Enable GitHub Pages with **GitHub Actions** as its source in repository settings.

## Project Structure

```text
RiskLens/
|
+-- data/
|
+-- notebooks/
|   +-- 00_lock_split.ipynb
|   +-- 01_eda.ipynb
|   +-- 02_preprocessing_check.ipynb
|   +-- 03_baselines.ipynb
|   +-- 04_models.ipynb
|   +-- 05_calibration.ipynb
|   +-- 06_thresholds.ipynb
|   +-- 07_final_test.ipynb
|   `-- 08_errors_shap.ipynb
|
+-- src/
|   +-- preprocessing.py
|   `-- evaluation.py
|
+-- figures/
|
+-- results/
|
+-- website/
|   +-- data/
|   +-- index.html
|   +-- styles.css
|   `-- app.js
|
+-- requirements.txt
+-- README.md
`-- .gitignore
```

## Technologies Used

- Python
- Pandas and NumPy
- Matplotlib and Seaborn
- Scikit-learn
- XGBoost
- SHAP
- Jupyter Notebook
- HTML, CSS and JavaScript
- Git and GitHub

## Limitations

- The dataset contains limited customer information.
- Historical data may not represent current financial behaviour.
- Predictions do not establish causal relationships.
- Classification thresholds require real-world cost considerations.
- Group fairness has not been fully audited.

## Evaluation Boundaries

- Hyperparameter selection and development score reporting reuse folds; development scores are selection-influenced. The held-out test is the primary generalization estimate.
- The random split does not establish performance on future periods or new lending populations. The source has 609 repeated full rows; 173 holdout rows have feature profiles also present in development data. The nonmatching test subset gives ROC-AUC 0.8690 and average precision 0.4040. Identical profiles do not prove shared borrower identity. See `results/data_audit.json`.
- Preliminary training-set calibration plots are diagnostic only; model comparisons should use out-of-fold results.
- The website error audit now summarizes all 30,000 test records. The older SHAP examples and first-1,000-development-row SHAP summary remain illustrative and explain a separate uncalibrated model.
- A 300-resample percentile bootstrap gives a conditional test AP interval of 0.3809-0.4273. It does not include training, model-selection or population-shift uncertainty.
- No real financial savings, production deployment, or complete fairness audit has been demonstrated.

## Future Improvements

- Extend the completed calibrated-model comparison to independently collected data.
- Conduct a detailed fairness evaluation.
- Investigate features available before the first recorded late payment and validate them on independent data.
- Validate on later time periods and borrower-disjoint data when identifiers become available.

## AI-use disclosure and responsibility

We used OpenAI Codex for assistance with code development, experiment execution, debugging, visualization and editing. We reviewed the methods and results and take responsibility for the submitted conclusions.

The post-course benchmark and interface extensions were developed with OpenAI Codex. The original submission and its authorship are documented below.

## Original course team contributions

- **G Surya Siddardha Reddy:** Led data access and auditing, preprocessing, baseline and model comparisons, and probability calibration.
- **Marimireddy Deekshith Reddy:** Led evaluation design, threshold and error analysis, website interactions, reproducibility checks, and deployment.
- **Both:** Defined the research question, interpreted the results, reviewed the limitations, and documented the experimental reasoning for assessment through the website and repository.

## Authors

**G Surya Siddardha Reddy** and **Marimireddy Deekshith Reddy**

GitHub profiles: [G Surya Siddardha Reddy (@siddu834)](https://github.com/siddu834) and [Marimireddy Deekshith Reddy (@deekshith-reddy-m)](https://github.com/deekshith-reddy-m).

---

*RiskLens - Exploring credit risk through machine learning and explainable AI.*


## Sources and course submission

Data: [Give Me Some Credit](https://www.kaggle.com/competitions/GiveMeSomeCredit/data). Library references: [scikit-learn](https://scikit-learn.org/stable/), [XGBoost](https://xgboost.readthedocs.io/), [imbalanced-learn](https://imbalanced-learn.org/stable/), and [SHAP](https://shap.readthedocs.io/). The browser evaluator is a project implementation of exported tree traversal, original preprocessing and isotonic interpolation.


### Calibrated logistic regression comparison

After notebook 06, run `python scripts/compare_calibrated.py` from the repository root. The script fits isotonic-calibrated balanced logistic regression on the same development folds as the saved fixed XGBoost predictions. Per-fold and pooled metrics are in [the paired comparison](results/calibrated_comparison.csv).

The comparison script also exports paired development predictions and a 300-resample paired bootstrap in `results/calibrated_uncertainty.json`. These intervals condition on fixed development predictions and exclude retraining and model-selection uncertainty. The same command regenerates the review-budget interaction data.
