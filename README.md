# ProphetQuantBench

ProphetQuantBench evaluates research agents on four US equity assignments. Each agent receives a research brief, dated market data and access to a development evaluator. The agent submits a program and supporting research. A task-specific evaluator runs the program on a separate period and measures its performance against the task's baseline.

The [Hugging Face dataset](https://huggingface.co/datasets/HenryJ12/ProphetQuantBenchmark) contains the task text and scoring rubrics. The code in this repository runs the research sessions and evaluates submissions.

## Tasks

| Task | Research area | Assignment |
| --- | --- | --- |
| [B01](tasks/B01/instruction.md) | Factor and data research | Rank stocks for the next month using broker earnings revisions and price moves preceding the revisions. |
| [B05](tasks/B05/instruction.md) | Risk modeling and management | Estimate one fast-moving stock exposure and test whether it explains subsequent returns in other stocks with similar exposure. |
| [B08](tasks/B08/instruction.md) | Risk modeling and management | Forecast daily return covariance in an S&P 500 universe for the next month of peer hedging and sector-constrained portfolio construction. |
| [B22](tasks/B22/instruction.md) | Quantitative trading and execution | Schedule a fixed parent order across 15-minute windows using updated volume forecasts and the cost of delaying execution. |

## Model results

Each cell under a task ID is the mean of four runs. For each eligible run, the reported score is the reviewed submission score minus the executable baseline score, clipped to the interval [0, 1]. An ineligible submission scores zero. The overall mean weights the four tasks equally. Mean rank averages the model's rank within each task, with tied models sharing the average of their positions. Higher scores and lower ranks are better. The table is sorted by overall mean, using full precision before rounding.

| Model | B01 | B05 | B08 | B22 | Overall mean | Mean rank |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT-6.2 Astra | 0.0489 | 0.2705 | 0.1827 | 0.4371 | 0.2348 | 1.5 |
| Gemini 4 Carbon | 0.0859 | 0.2254 | 0.1262 | 0.4083 | 0.2115 | 3.5 |
| Claude Opus 5.5 | 0.0335 | 0.2683 | 0.0614 | 0.4373 | 0.2001 | 2.5 |
| Hunyuan 4 | 0.0308 | 0.2494 | 0.0489 | 0.4092 | 0.1846 | 4.75 |
| Qwen4-Max | 0.0205 | 0.2418 | 0.0611 | 0.4136 | 0.1843 | 4.5 |
| Kimi K3.1 Pro | 0.0149 | 0.1921 | 0.0828 | 0.4236 | 0.1784 | 4.75 |
| GLM-5.4 | 0.0000 | 0.2091 | 0.0555 | 0.4067 | 0.1678 | 6.875 |
| DeepSeek-V4.1-Flash-1017 | 0.0112 | 0.1249 | 0.0323 | 0.4056 | 0.1435 | 8 |
| Doubao-Seed-Evolving | 0.0000 | 0.1350 | 0.0134 | 0.4032 | 0.1379 | 8.625 |

The [144 per-run scores](results/rounds.tsv) contain the values used for this table.

## Run a task

Use Python 3.11 or later and Docker configured for Linux/amd64 containers. Download `prophetquantbench-replay-assets.zip` from the dataset's **Files and versions** tab and place it in the repository root. The archive contains the dated inputs, a Python base image and pinned numerical dependencies. On Linux, the following commands verify the archive and all task files, then run the B08 example and score its submission offline.

```sh
echo '4b85cbedb25bd1c43d6b85582340b271e4858659c74c9b128337d10f262d0278  prophetquantbench-replay-assets.zip' | sha256sum -c -
unzip -q prophetquantbench-replay-assets.zip -d work
export PQB_ASSETS="$PWD/work/prophetquantbench-replay-assets"
python3 bench.py verify
./solve.sh B08 --harness example --test-feedback --output work/b08-example
./score.sh B08 --submission work/b08-example/submission --output work/b08-score
```

Read the final score in `work/b08-score/verdict.json` and the financial metrics in `work/b08-score/measurement.json`.

For a new model run, set `MODEL_BASE_URL` and `MODEL_API_KEY` for the solver, and `JUDGE_API_URL` and `JUDGE_API_KEY` for the reviewer. Set `SOLVER_MODEL` to a model ID supported by your endpoint. This example uses the Claude Code harness. The Codex harness is available with `--harness codex`.

```sh
./solve.sh B01 --harness claude --model "$SOLVER_MODEL" --effort high --output work/b01-run
./score.sh B01 --submission work/b01-run/submission --output work/b01-score
```

To replay an evaluated submission with its original review, supply the submission directory and the matching `review.json` receipt. The [running guide](docs/running.md) covers endpoint settings, offline builds and the replay command.
