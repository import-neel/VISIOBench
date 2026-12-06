# VISIOBENCH Methodology

## 1. Benchmark Design Principles

VISIOBENCH is built around three core principles for Track 2 (Visual Problem & Model Evaluation):

1. **Zero Data Contamination:** Datasets are generated procedurally on demand from configurable seeds rather than scraped from static public corpora.
2. **Ground-Truth Independence:** Expected answers are computed directly from the underlying Pandas/NumPy data structures and explicit machine-readable question specifications (`spec`), completely isolated from any AI model.
3. **Visual-Only Prompting:** During evaluation, only the rendered chart PNG image and natural-language question are transmitted to the multimodal model.

## 2. Dataset Synthesis

| Chart Type | Low Complexity | Medium Complexity | High Complexity |
|---|---|---|---|
| **Bar** | 4–5 categories, multiples of 5 | 6–8 categories, distinct integers | 8–11 categories, 1-decimal floats |
| **Line** | 4–5 time steps, smooth steps | 6–8 time steps, controlled noise | 8–11 time steps, decimals + noise |
| **Grouped Bar** | 3–4 groups × 2 series | 4–6 groups × 2 series | 5–7 groups × 3 series (decimals) |
| **Pie** | 4–5 slices summing to 100% | 5–6 slices summing to 100% | 6–7 slices summing to 100.0% |
| **Scatter** | 4–5 labeled points (`P1..Pn`), low noise | 6–8 points, moderate noise | 8–11 points, decimals + higher dispersion |

Strict uniqueness constraints prevent ambiguous ties on extrema (`max`, `min`) and consecutive step increases (`largest_step_increase`). Percentage-domain line and scatter plots are bounded cleanly below `100%`.

## 3. Question Taxonomy

Every chart receives verifiable questions drawn across five reasoning categories:
- `max_min`: Extrema identification (`extrema_label`)
- `value_extraction`: Exact point/bar/slice lookup (`value_at`)
- `comparison`: Pairwise ranking (`compare_higher`) and absolute difference (`abs_diff`, `range_span`)
- `aggregation`: Subset sums (`sum_selected`), full-series totals (`sum_series`), and arithmetic averages (`mean_series`)
- `trend_interpretation`: Endpoint direction (`overall_trend`), largest consecutive step gain (`largest_step_increase`), and scatter correlation direction (`scatter_correlation`)

## 4. Answer Normalization & Scoring

- **Numeric Responses:** Strips thousand separators, currency symbols (`$`, `€`, `£`), and unit tokens (`%`, `ms`, `MWh`, `M`, `k`). Accepts exact matches within `max(tolerance, |expected| * relative_tolerance)` where `tolerance` is `0.25–0.6` (`0.015–0.02` relative). Multi-number paragraphs without a concluding `=` or `ANSWER:` line are rejected as ambiguous.
- **Label Responses:** Case- and whitespace-normalized. Guarded substring checks accept short full-sentence answers only when no conflicting candidate label from the same chart appears in the answer.
- **Trend/Correlation Responses:** Matches canonical directional phrases and explicit aliases while checking for negation/opposition contradictions.
- **API Error Isolation:** Exceptions (`api_error`), empty outputs (`missing_response`), and skipped items (`unevaluated`) are recorded separately and excluded from the accuracy denominator:
  $$\text{Accuracy} = \frac{\text{Correct}}{\text{Correct} + \text{Incorrect}} \times 100\%$$

## 5. Multi-Provider Visual-Only Batching & Held-Until-Complete Evaluation

- Questions referencing the same `chart_id` are evaluated together in a single structured JSON call per chart PNG (with automatic per-question fallback if any answer is omitted), avoiding redundant image encoding while preserving full 160-DPI resolution.
- Partial metrics and row-by-row results are withheld while scanning is active (`status == "running"`) and published together once every chart in the batch completes.
