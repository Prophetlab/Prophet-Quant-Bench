# Prophet Quant Bench

Prophet Quant Bench evaluates how a research agent handles a desk assignment, from dated observations and development experiments to a frozen executable submission. The released collection comprises four US equity tasks. Prophet Quant Datasets follows the same research and assessment design and reserves benchmark task families for evaluation. B08 is the benchmark demonstration on the dataset page.

The [Hugging Face dataset](https://huggingface.co/datasets/HenryJ12/ProphetQuantBenchmark) supplies the assignments, dated inputs, assessment cards and results. The [benchmark article](https://prophet-lab.com/benchmarks/prophet-quant-bench/) describes the research settings.

## Tasks

| Task | Research area | Assignment |
| --- | --- | --- |
| [B01](tasks/B01/instruction.md) | Factor and data research | Rank stocks for the next month using broker earnings revisions and price moves preceding the revisions. |
| [B05](tasks/B05/instruction.md) | Risk modeling and management | Estimate one fast-moving stock exposure and test whether it explains subsequent returns in other stocks with similar exposure. |
| [B08](tasks/B08/instruction.md) | Risk modeling and management | Forecast daily return covariance in an S&P 500 universe for the next month of peer hedging and sector-constrained portfolio construction. |
| [B22](tasks/B22/instruction.md) | Quantitative trading and execution | Schedule a fixed parent order across 15-minute windows using updated volume forecasts and the cost of delaying execution. |

## Three assessments

**Business Performance Assessment (0–1).** Each task combines financial metrics in predeclared units and applies its scientific-review deductions. Subtract the separately replayed executable baseline from the reviewed submission and clip the per-run difference to [0, 1]. An ineligible submission receives zero.

**Research Capability Assessment (0–100).** Each task allocates 100 points across mathematics, financial reasoning, engineering, experimental design, research iteration and generalization. Two reviewers independently assess the same anonymous final submission and its public research evidence. Equal item ratings stand. A separate referee first grades disputed items blind, then checks the reviewers’ anonymized observations against the evidence and assigns each item its final points. Missing platform evidence can yield an interval. All 148 released capability outcomes are numeric.

**Cross-Period Gain Consistency Assessment (0–100).** Replay the same frozen submission and executable baseline on both complete windows. Let p and q be the development and evaluation objective gains before review deductions or clipping. If max(|p|, |q|) is below the task’s materiality floor, report N/A. Otherwise a nonpositive gain in either window receives zero. For two positive gains, report 100 × (1 − |p − q|/(p + q)). An unavailable replay is N/A. Gains and consistency are published together, so a reader can distinguish a small repeatable improvement from a large one.

## Four-task results

| Model | Business Performance Assessment (0–1) | Research Capability Assessment (0–100) | Cross-Period Gain Consistency Assessment (0–100) | Valid gain pairs |
|---|---:|---:|---:|---:|
| GPT-6.2 Astra | 0.2348 | 90.19 | 76.72 | 16/16 |
| Gemini 4 Carbon | 0.2115 | 76.06 | 78.87 | 16/16 |
| Claude Opus 5.5 | 0.2001 | 87.19 | 67.48 | 16/16 |
| Hunyuan 4 | 0.1846 | 81.44 | 69.39 | 16/16 |
| Qwen4-Max | 0.1843 | 79.69 | 68.66 | 15/16 |
| Kimi K3.1 Pro | 0.1784 | 76.81 | 72.64 | 15/16 |
| GLM-5.4 | 0.1678 | 77.69 | 62.42 | 16/16 |
| DeepSeek-V4.1-Flash-1017 | 0.1435 | 71.75 | 64.03 | 15/16 |
| Doubao-Seed-Evolving | 0.1379 | 72.56 | 56.43 | 15/16 |

Each model completed four attempts per task. We average valid observations within each task and weight the four task means equally. Four B01 gain pairs were unavailable. The business and capability columns cover all attempts. Four additional Muse Wonder attempts appear in the B08 results. [All 148 runs](results/public_rounds.tsv) · [Task-level results](results/model_by_task.tsv).

## Rebuild the research environments

Use Python 3.11+ and Docker for Linux/amd64. Download the matching [Hugging Face snapshot](https://huggingface.co/datasets/HenryJ12/ProphetQuantBenchmark), including its replay-assets ZIP. From this checkout:

~~~sh
python3 scripts/check_dataset.py /path/to/hf-snapshot
python3 scripts/assemble_release.py --dataset /path/to/hf-snapshot --output ./collection
cd collection
python3 run.py verify
python3 run.py prepare B08 --output ready/B08
harbor run -p ready/B08 -a oracle
~~~

The assembler verifies the hashes of task definitions, cards, code, market inputs and offline scientific dependencies. Each prepared task has its own environment, baseline, reference implementation and verifier. The outcome tables describe 148 previously completed submissions. To produce a new submission and development receipts:

~~~sh
python3 run.py solve B08 --harness example --test-feedback --output work/example
python3 run.py grade B08 --baseline --output out/baseline
python3 run.py grade B08 --submission work/example/submission --output out/business
python3 run.py gain-consistency B08 --submission work/example/submission --output out/gains.json
cp shared/runtime/independent/config.example.json reviewers.json
python3 run.py capability B08 --submission work/example/submission --public-feedback work/example/feedback --config reviewers.json --output out/capability
~~~

For a model-driven session choose `--harness codex` or `--harness claude`, supply `--model`, and set `MODEL_BASE_URL` and `MODEL_API_KEY`. The example harness exercises the local solver and feedback path. The verifier can replay bound business reviews for the bundled baseline and reference offline. An unseen submission needs `JUDGE_API_URL`, `JUDGE_API_KEY` and `JUDGE_MODEL`, or a bound review supplied with `--review`. For a live capability assessment, install Codex CLI and configure the three roles in `reviewers.json` with your own credentials. The recorded panel used DeepSeek Flash and GPT‑6.2 Sol for initial reviews and GPT‑6.2 Astra for adjudication, all at max reasoning effort. Live model judgments and new research sessions may vary.

The original `bench.py`, `solve.sh` and `score.sh` entry points continue to work with the v05 replay assets. See [running the benchmark](docs/running.md).
