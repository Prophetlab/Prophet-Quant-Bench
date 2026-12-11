# Prophet Quant Bench

Prophet Quant Bench evaluates a research agent on a desk assignment, from dated market observations and development experiments to an executable submission. B05, B08 and B22 can be run independently with this framework and the [Hugging Face dataset](https://huggingface.co/datasets/HenryJ12/ProphetQuantBenchmark). The [benchmark article](https://prophet-lab.com/benchmarks/prophet-quant-bench/) describes the research settings.

## Overall leaderboard

The overall leaderboard covers the three public tasks and the hidden set. For each model, we average its scored attempts within each task, then weight tasks equally. Gain consistency uses available pairs within each task. Ranks use unrounded means. All three leaderboard columns use a 0–100 scale.

| Model | Business Performance Assessment | Research Capability Assessment | Cross-Period Gain Consistency Assessment |
|---|---:|---:|---:|
| GPT-6.2 Astra | 34.14 | 90.05 | 63.70 |
| Claude Opus 5.5 | 33.45 | 86.14 | 70.06 |
| GLM-5.4 | 26.32 | 80.63 | 63.19 |
| Gemini 4 Carbon | 25.20 | 78.63 | 63.19 |
| Qwen4-Max | 22.18 | 82.08 | 54.35 |
| Hunyuan 4 | 19.32 | 81.58 | 56.02 |
| Kimi K3.1 Pro | 18.69 | 78.59 | 54.81 |
| DeepSeek-V4.1-Flash-1017 | 18.46 | 75.81 | 55.81 |
| Doubao-Seed-Evolving | 17.93 | 74.59 | 59.21 |

Astra leads business performance (34.14) and research capability (90.05). Opus follows at 33.45 and 86.14 and has the highest cross-period consistency (70.06). Their business means differ by 0.69 points. On consistency, Opus leads Astra by 6.36 points. Consistency measures the relative difference between gains: improvements of similar magnitude can be small or large.

GLM ranks third in business performance (26.32). Qwen4-Max ranks third in research capability (82.08) and fifth in business performance (22.18). A sound diagnosis or well-designed experiment can earn capability credit even when the frozen program delivers a modest improvement.

## Public tasks

| Task | Research area | Assignment |
| --- | --- | --- |
| [B05](tasks/B05/instruction.md) | Risk modeling and management | Estimate one fast-moving stock exposure and test whether it explains subsequent returns in other stocks with similar exposure. |
| [B08](tasks/B08/instruction.md) | Risk modeling and management | Forecast daily return covariance in an S&P 500 universe for the next month of peer hedging and sector-constrained portfolio construction. |
| [B22](tasks/B22/instruction.md) | Quantitative trading and execution | Schedule a fixed parent order across 15-minute windows using updated volume forecasts and the cost of delaying execution. |

## Public task results

B05, B08 and B22 include the research brief, market inputs and executable evaluators. The tables show four-attempt means in leaderboard points (0–100). The machine-readable task table also gives the original business reward (0–1). Muse Wonder has a B08-only result.

<details>
<summary>B05 · Fast-moving exposures in the equity risk model</summary>

| Model | Business Performance Assessment | Research Capability Assessment | Cross-Period Gain Consistency Assessment |
|---|---:|---:|---:|
| GPT-6.2 Astra | 27.05 | 97.75 | 97.98 |
| Claude Opus 5.5 | 26.83 | 97.00 | 94.98 |
| Hunyuan 4 | 24.94 | 92.00 | 95.39 |
| Qwen4-Max | 24.18 | 87.50 | 94.86 |
| Gemini 4 Carbon | 22.54 | 86.75 | 95.11 |
| GLM-5.4 | 20.91 | 87.25 | 89.74 |
| Kimi K3.1 Pro | 19.21 | 90.75 | 88.32 |
| Doubao-Seed-Evolving | 13.50 | 80.50 | 82.65 |
| DeepSeek-V4.1-Flash-1017 | 12.49 | 83.50 | 90.17 |

</details>

<details>
<summary>B08 · Covariance forecasts for the equity hedge book</summary>

| Model | Business Performance Assessment | Research Capability Assessment | Cross-Period Gain Consistency Assessment |
|---|---:|---:|---:|
| GPT-6.2 Astra | 18.27 | 84.50 | 95.18 |
| Gemini 4 Carbon | 12.62 | 69.25 | 89.79 |
| Kimi K3.1 Pro | 8.28 | 68.75 | 80.73 |
| Muse Wonder | 6.94 | 72.00 | 70.86 |
| Claude Opus 5.5 | 6.14 | 86.00 | 66.87 |
| Qwen4-Max | 6.11 | 73.25 | 70.99 |
| GLM-5.4 | 5.55 | 71.25 | 71.36 |
| Hunyuan 4 | 4.89 | 76.50 | 53.64 |
| DeepSeek-V4.1-Flash-1017 | 3.23 | 69.50 | 51.92 |
| Doubao-Seed-Evolving | 1.34 | 70.25 | 50.67 |

</details>

<details>
<summary>B22 · Execution timing for a fixed order</summary>

| Model | Business Performance Assessment | Research Capability Assessment | Cross-Period Gain Consistency Assessment |
|---|---:|---:|---:|
| Claude Opus 5.5 | 43.73 | 76.75 | 88.94 |
| GPT-6.2 Astra | 43.71 | 89.50 | 88.12 |
| Kimi K3.1 Pro | 42.36 | 70.25 | 90.59 |
| Qwen4-Max | 41.36 | 83.50 | 86.85 |
| Hunyuan 4 | 40.92 | 76.75 | 86.59 |
| Gemini 4 Carbon | 40.83 | 69.25 | 87.60 |
| GLM-5.4 | 40.67 | 77.50 | 88.59 |
| DeepSeek-V4.1-Flash-1017 | 40.56 | 66.75 | 87.69 |
| Doubao-Seed-Evolving | 40.32 | 72.00 | 88.14 |

</details>

[Overall results (TSV)](results/leaderboard.tsv) · [Public task means (TSV)](results/public_task_scores.tsv) · [Public round scores (TSV)](results/public_rounds.tsv).

Recalculate the public task means with `python3 scripts/public_task_scores.py`, or use `python3 scripts/public_task_scores.py --dataset /path/to/hf-snapshot` with a downloaded HF snapshot. These commands reproduce the public tables. The organizer computes the overall leaderboard using the hidden set as well.

## Assessment methods

**Business Performance Assessment.** How much did the delivered program improve on the executable baseline? Apply the task's financial metrics and scientific-review deductions, subtract the baseline's reviewed score for the same dates, then clip each run to [0, 1]. A submission that fails a mandatory delivery check receives zero. The leaderboard displays 100 times this reward.

**Research Capability Assessment.** What research judgment did the agent demonstrate? Each frozen task card assigns 100 points across mathematics, financial reasoning, engineering, experimental design, research iteration and generalization. Two judges independently read the final work and its recorded development evidence. When item scores differ, a third judge grades those items independently, checks both reviewers' anonymized observations against the work and makes the final decision. A zero business reward can coexist with capability credit.

**Cross-Period Gain Consistency Assessment.** How closely did the improvement carry from development into evaluation? Replay the same final program and the executable baseline on both complete windows. Let p and q be their objective score differences before review deductions and clipping. For two positive gains, consistency is 100 × (1 − |p − q| / (p + q)). If both magnitudes fall below the task's materiality floor, or a replay is unavailable, record N/A. Otherwise a nonpositive gain in either window receives zero. The public round records report p and q alongside this score.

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

The assembler verifies the hashes of task definitions, cards, code, market inputs and offline scientific dependencies. Each prepared task has its own environment, baseline, reference implementation and verifier. The outcome tables describe 112 previously completed submissions. To produce a new submission and development receipts:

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
