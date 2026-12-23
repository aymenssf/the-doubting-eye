# Running The Doubting Eye

## Static replay

Node 24, npm and the checked-in replay assets are sufficient for `make console`. Open `console/dist/index.html` from disk. For a static host, keep `console/web/index.html` and its WebP files together. That build loads only the first scan at startup. The FR / EN selector remembers the language in the browser. From `console/`, run `node check.mjs` with Chrome installed, then `node tour.mjs` with FFmpeg to capture the short walkthrough. Views are rotated, brightened and WebP compressed for display. The original images were used for scoring.

The Verify workflow runs tests, builds the site and saves the HTML artifact. The separate Pages workflow requires a manual dispatch on a repository configured for Pages via Actions. It uploads only `console/web`. The public build has no backend, credentials, uploads or inference endpoint. The 63 practice verdicts stay in browser storage. The cost tab scales test counts by daily volume and assumes perfect human decisions. It does not tune the server.

## Model and experiment setup

Use Python 3.12 and uv. See [training instructions](../GUIDE.fr.md) for the dataset terms and splits. Keep original reports in a separate checkout if you want to compare runs. The following commands regenerate outputs.

```sh
make console
make setup data test
make train export bench
make offline SPLIT=val
make lab
make router
make offline SPLIT=test
make replay
```

Build the console once before replay. The lab uses the cached ImageNet weights, creates patch memory and trains the auxiliary heads. The optional router target downloads about 1 GB of [Qwen weights](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) and installs Transformers in an isolated directory. The hosted agent is a separate optional experiment with a different prompt and budget. Keep its credentials out of the replay.

The test step is for frozen policies only. The replay target needs test records, the calibration feature cache, Node dependencies and the [KolektorSDD archive](https://www.vicos.si/resources/kolektorsdd/). It generates the stress study, quality limits and the chart data in `reports/visuals.json`. Both vision test results and both CPU benchmarks must be present. Do not mix caches from different checkpoints. Re-run the experiments after training or export.

## Local serving and rollback

```sh
.venv/bin/python -m eval.registry --register fp32
.venv/bin/python -m eval.registry --register int8
.venv/bin/python -m eval.registry --activate 2
```

Use the version numbers returned by MLflow. On a fresh registry, 1 and 2 correspond to FP32 and INT8. Activation checks both hashes, updates the champion alias and writes a local manifest. Start `make mcp` and, in another shell, `REGISTERED=1 QUALITY_GUARD=1 make api`. Inspect [health](http://127.0.0.1:8000/health) and [the console](http://127.0.0.1:8000/). To roll back, activate the previous version and restart the API. Without the flags the default is INT8 fixed with no drift intervention, matching the original test. Guard limits are separate from the model bundle and specific to KSDD2.

The Local API tab accepts an image and saves the evidence under `artifacts/inspections`. A REVIEW can receive one PASS or FAIL with a note. `make feedback` trains a candidate classifier on the training pool plus eligible uploads. It excludes exact RGB pixel matches across all four manifests and repeated uploads. Check provenance and near duplicates before using new data. The command records before/after validation AP and parameters in `artifacts/candidate.json` when eligible cases exist. It never replaces production weights.

## Monitoring

```sh
REGISTERED=1 QUALITY_GUARD=1 docker compose --profile monitor up --build
```

Grafana on localhost port 3000 loads the dashboard in this directory. Prometheus on port 9090 scrapes `/metrics` every five seconds. Counters are process-local and reset on restart. The input shift fraction covers the last 50 guarded inspections. Use one worker. The API, Grafana and MCP setup is intended for a private development machine.

With ports 8000 and 8100 free and a registered version active, run `make load`. Locust starts four clients, each cycling through 50 validation inputs on loopback. The configured 15-second smoke run produced [594 successful inspections](../reports/load.csv), p50 82 ms and p95 120 ms. The throughput reported by Locust was 47.1 POST requests/s. This brief run does not estimate long-term capacity. Evidence is written to disk for each request. Run `.venv/bin/python -m eval.console_check` for the integrated browser smoke test with the same services.
