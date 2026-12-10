# Running the benchmark

For the Harbor release, independent assessments and new research sessions, see the [release workflow](../README.md#rebuild-the-research-environments). The commands below document the original v05 asset interface.

## Files and environment

The dataset package contains the assignments, typed rubrics, feedback-tool definitions, prompts and submission contracts. The replay-assets archive supplies the data and runtime dependencies. Its content-addressed store maps each file to one or more task paths. `tasks/B05.json` in that archive, for example, lists the inputs for the B05 development and evaluation periods. A single downloaded object can serve both periods or multiple tasks.

Set `PQB_ASSETS`, or pass `--assets PATH` to either entry point. `python bench.py list` prints the assignment IDs. `python bench.py verify` verifies the repository and asset manifests. The science image is built from the supplied Python base image and hash-pinned wheels. Select a Docker engine with the standard `DOCKER_HOST` setting. Host-side temporary files use an ephemeral directory beside the replay assets, or the path selected by `PQB_TMPDIR`. Reserve at least 4 GiB for an evaluation container and space for the extracted data and Docker layers.

## Research sessions

`solve.sh` starts the native CLI in a container with development data, task tools, a working directory and a submission directory. The `evaluate` MCP tool snapshots the nominated program and runs a separate development replay. Each task specifies the quick/full measurement windows and call allowances. The research container uses an isolated network. Model traffic is forwarded through a session gateway that holds the API credential. Set `PQB_EGRESS_NETWORK` when your Docker engine uses a named egress network.

| Setting | Use |
|---|---|
| `MODEL_BASE_URL` | HTTPS API base, including an API version prefix when required |
| `MODEL_API_KEY` | Credential for the selected Messages or Responses endpoint |
| `--harness claude` / `--harness codex` | Native Claude Code or Codex CLI |
| `--model`, `--effort` | Model identifier and supported reasoning setting |
| `PQB_CA_BUNDLE` | Optional PEM trust bundle for a model endpoint using its own certificate authority |
| `PQB_CLI_ARCHIVES` | Directory of the two official Linux/amd64 CLI archives listed in `environment/agent.lock.json`, for an offline agent-image build |
| `--agent-image TAG` | A locally installed compatible research image |

The initial agent-image build fetches the two pinned CLI distributions when the archives are not supplied. A live agent needs access to its API. Model outputs can vary across independent runs. The output directory contains the submitted program, work files, tool responses and a session log. Choose a new directory for each run.

## Scientific evaluation

`score.sh TASK --submission DIR --output DIR` runs the matching evaluator. The candidate executable receives one task-defined snapshot at a time. The evaluator computes the financial measures and their matched-control counterparts. For each metric it applies the task's direction, unit, transformation and weight. The program review examines task alignment, metric integrity and research consistency. Severe findings require evidence from the delivered execution path. The task specification in `tasks/TASK/task.json` defines the economic measures and review criteria.

To review a new submission, set `JUDGE_API_URL` to an HTTPS Chat Completions API base and `JUDGE_API_KEY` to its credential. `JUDGE_MODEL` selects an alternative review model when needed. Starting a fresh review sends the assignment, the selected final research files and measured quantities to the configured endpoint. The default model and reasoning setting are specified per task. Save the resulting `review.json` alongside the submission. The second command below reuses that adjudication offline. Keep the evaluator-owned receipt outside the submission.

```sh
./score.sh B05 --submission ./work/b05/submission --output ./work/b05-evaluation
./score.sh B05 --submission ./work/b05/submission --review ./work/b05-evaluation/review.json --output ./work/b05-replay
```

A review receipt binds the submission contents, task contract and measured quantities. A fresh independent review can differ; the receipt fixes that input for repeat evaluation. The B08 example uses the included comparator and its fixed review. Evaluation writes `measurement.json`, the applicable `review.json` and `verdict.json`.

The verdict records the reviewed composite as `raw` and the executable comparator as `baseline_raw`. For an eligible submission, `score` and `value` equal max(0, min(1, raw − baseline_raw)). The eligibility gate assigns zero to an invalid delivery.
