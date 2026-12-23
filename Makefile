PY=.venv/bin/python
ENGINE?=int8
STRATEGY?=fixed
SPLIT?=val
export ENGINE STRATEGY
export GRADIO_ANALYTICS_ENABLED=False
export MPLCONFIGDIR=$(CURDIR)/artifacts/mpl
.PHONY: setup data train smoke export calibrate evaluate bench annotate test api mcp demo compare offline
setup:
	uv sync --frozen --python 3.12
data:
	mkdir -p data
	test -f data/KSDD2.zip || curl -fL --retry 3 https://go.vicos.si/kolektorsdd2 -o data/KSDD2.zip.part && (test -f data/KSDD2.zip || mv data/KSDD2.zip.part data/KSDD2.zip)
	echo "edcdb486809b24f1d17b785e30c52fafc5999554dd5fe18ddf77b61ceb6f36a8  data/KSDD2.zip" | shasum -a 256 -c -
	$(PY) -m app.vision.data
train:
	$(PY) -m app.vision.train
smoke:
	$(PY) -m app.vision.train --smoke
export:
	$(PY) -m app.vision.export
bench:
	$(PY) -m eval.benchmark fp32
	$(PY) -m eval.benchmark int8
calibrate:
	$(PY) -m app.vision.calibration $(ENGINE) $(STRATEGY)
evaluate:
	$(PY) -m eval.run $(ENGINE) $(STRATEGY) --split $(SPLIT)
compare:
	$(PY) -m eval.compare $(SPLIT)
offline:
	@set -e; for model in fp32 int8; do for method in vision fixed; do $(MAKE) calibrate ENGINE=$$model STRATEGY=$$method; done; done
	@set -e; for model in fp32 int8; do for method in vision fixed; do $(MAKE) evaluate ENGINE=$$model STRATEGY=$$method SPLIT=$(SPLIT); done; done
	$(MAKE) compare SPLIT=$(SPLIT)
annotate:
	$(PY) -m eval.annotate
test:
	.venv/bin/ruff check app tests eval
	.venv/bin/pytest -q
api:
	$(PY) -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000
mcp:
	$(PY) -m app.mcp_server.server
demo:
	$(PY) -m app.demo.main
.PHONY: reports
reports:
	$(PY) -m eval.report
	$(PY) -m eval.failures
	$(PY) -m eval.video

.PHONY: console lab router replay load feedback
console:
	cd console && npm ci && npm run build
lab:
	$(PY) -m eval.features
	$(PY) -m eval.run int8 fixed --split val
	$(PY) -m eval.study
router:
	uv pip install --python $(PY) --target artifacts/lm-packages transformers==4.57.3 'numpy<2.4'
	mkdir -p artifacts/qwen
	@set -e; for file in config.json tokenizer_config.json tokenizer.json model.safetensors; do test -f artifacts/qwen/$$file || (curl -fsSL --retry 2 https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/resolve/main/$$file -o artifacts/qwen/$$file.part && mv artifacts/qwen/$$file.part artifacts/qwen/$$file); done
	echo 'fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe  artifacts/qwen/model.safetensors' | shasum -a 256 -c -
	PYTHONPATH=artifacts/lm-packages $(PY) -m eval.router
	$(PY) -m eval.study
replay:
	test -f data/KSDD1.zip || (curl -fsSL --retry 2 https://go.vicos.si/kolektorsdd -o data/KSDD1.zip.part && mv data/KSDD1.zip.part data/KSDD1.zip)
	$(PY) -m eval.replay
	$(PY) -m eval.visuals
	cd console && npm run build
load:
	test -f artifacts/load-env/bin/locust || (uv venv --python 3.12 artifacts/load-env && uv pip install --python artifacts/load-env/bin/python locust==2.48.0)
	$(PY) -m eval.loadrun
feedback:
	$(PY) -m eval.feedback
