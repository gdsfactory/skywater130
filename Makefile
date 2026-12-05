install: modules
	uv venv --python 3.12
	uv sync --extra docs --extra dev

rm-samples:
	rm -rf samples

dev: modules
	uv sync --all-extras
	uv pip install -e .
	curl -sf https://raw.githubusercontent.com/doplaydo/pdk-ci-workflow-public/main/templates/.pre-commit-config.yaml -o .pre-commit-config.yaml
	uv run pre-commit clean
	uv run pre-commit install

modules:
	git config --global --add safe.directory sky130
	git config --global --add safe.directory sky130/src
	git config --global --add safe.directory /__w/skywater130/skywater130
	git submodule
	git submodule update --init --recursive

ngspice:
	sudo apt-get update
	sudo apt-get install -y ngspice

test:
	uv run pytest -s -n logical

test-pex:
	uv run --no-sync python -c "import gfpex.gfpex"  # fail here, not skip in pytest, if gfpex or a dependency is missing
	uv run --no-sync pytest tests/test_pex_sky130.py -v

test-force: install
	uv run pytest -s -n logical --force-regen

test-gfp-projects:
	cd sky130--sample-projects/sky130--public--project && uv run --directory $(CURDIR) gfp test

cov:
	uv run pytest --cov=sky130

mypy:
	mypy . --ignore-missing-imports

doc:
	uv run python docs/write_components_doc.py

update-pre:
	pre-commit autoupdate

git-rm-merged:
	git branch -D `git branch --merged | grep -v \* | xargs`

release:
	git push
	git push --tags

build:
	rm -rf sky130/src/sky130_fd_sc_hd/timing
	find . -type d -name "tests" -exec rm -rf {} +
	rm -rf dist
	pip install build
	python -m build

tech:
	python3 install_tech.py

nbdocs:
	rm -rf docs/intro.md docs/rc_filter_analysis.md docs/inverter_design_tutorial.md \
		docs/intro_files docs/rc_filter_analysis_files docs/notebooks/*.md
	find notebooks -maxdepth 1 -mindepth 1 -name "*.ipynb" ! -name "inverter_design_tutorial.ipynb" | sort | \
		xargs -P4 -I{} uv run --extra docs jupyter nbconvert \
			--execute --to markdown --embed-images {} --output-dir docs
	# committed outputs: running it needs ngspice, the sky130A models, a drctesting checkout and gfpex (see the notebook)
	uv run --extra docs jupyter nbconvert --to markdown --embed-images notebooks/inverter_design_tutorial.ipynb --output-dir docs
	uv run python docs/hooks.py docs/intro.md docs/rc_filter_analysis.md

docs-pdf: nbdocs
	uv run python .github/write_layer_stack.py
	cp CHANGELOG.md docs/changelog.md
	uv run mkdocs build -f mkdocs-pdf.yml

docs: doc nbdocs
	uv run python .github/write_layer_stack.py
	cp CHANGELOG.md docs/changelog.md
	uv run --extra docs zensical build -f docs/zensical.toml

docs-serve: nbdocs
	uv run python .github/write_layer_stack.py
	cp CHANGELOG.md docs/changelog.md
	uv run --extra docs zensical serve -f docs/zensical.toml -a localhost:8080

update-changelog:
	claude -p "remove links and make a user friendly changelog from @CHANGELOG.md to @docs/changelog.md"

.PHONY: drc drc-sample doc docs docs-pdf build update-changelog test-pex
