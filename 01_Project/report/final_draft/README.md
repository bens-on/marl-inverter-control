# Report draft

Read `report_draft.html`; edit and execute `../../notebooks/04_project_report.ipynb`.
The notebook is the single narrative source. It has approximately 2,500 narrative
words, six figures, one comparison table, IEEE-style references, AI disclosure,
and a development appendix. Every performance value comes from saved results.

Rebuild from the project root with `python scripts/build_report.py` (requires Quarto).
The builder saves all notebook outputs before rendering with `--no-execute` and
embedded resources. It loads a saved actor for one predeclared validation-day replay;
it does not train or repeat final evaluation. The rendered HTML is the report
submission format. Review the draft in your own voice before submitting.

Source evidence lives in `../lv12_learning/study_summary.json`,
`../lv12_learning/numerical_crosscheck.json`, `../../configs/`,
`../../results/lv12_learning_v1/`, and `../../data/feeders/lv12/`.
The final test set is already consumed. No new tuning claims are made here.
