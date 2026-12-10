# PV Inverter Control

Alex Benson · ECE469 · Colorado State University

Learned and conventional P/Q control on an adapted twelve-house low-voltage feeder.
The study demonstrates a safety–energy tradeoff, not overall learned superiority.

## Folder order

- **00_Documentation** — code walkthrough and demonstration guide.
- **01_Project** — complete runnable study: code, data, models, tests, notebook, results.
- **02_Submission** — generated HTML report and code ZIP to upload to Canvas.

Start with [the project README](01_Project/README.md),
[the report draft](01_Project/report/final_draft/report_draft.html), and
[the demonstration guide](00_Documentation/DEMONSTRATION.html).

## Run from this folder

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r 01_Project/requirements.txt
python -m pip install --no-deps -e 01_Project
cd 01_Project
python scripts/demo.py
python -m unittest discover -s tests -q
jupyter lab notebooks/04_project_report.ipynb
```

The first two install commands are needed only for initial setup. The supplied
models load without retraining. See the project README for Quarto rendering and
submission packaging. `02_Submission` is generated and excluded from Git; rebuild
it with `python scripts/build_submission.py` from `01_Project`.

The scientific files retain their frozen relative paths inside `01_Project` so
checkpoint/source verification remains valid. The outer project folder can be
named **PV_Inverter_Control**; after moving or renaming it, recreate `.venv` and
repeat setup because virtual environments contain absolute paths.

OpenAI Codex assisted with code, debugging, analysis, and report preparation.
The author is responsible for verification and for explaining the submitted work.
