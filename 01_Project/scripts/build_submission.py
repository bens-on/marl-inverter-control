"""Package the final project from an explicit allowlist; exclude local scratch files."""

import hashlib
import json
from pathlib import Path
import shutil
from zipfile import ZIP_DEFLATED, ZipFile

PROJECT = Path(__file__).resolve().parents[1]
ROOT = PROJECT.parent
FILES = (
    "README.md",
    "pyproject.toml",
    "requirements.txt",
    "requirements-lock.txt",
    "data/README.md",
    "data/feeders/lv12/provenance.json",
    "data/feeders/lv12/source/12housenew.dss",
    "configs/lv12_learning_profiles_v1.json",
    "configs/lv12_learning_study_v1.json",
    "notebooks/04_project_report.ipynb",
    "report/final_draft/README.md",
    "report/final_draft/report_draft.html",
    "report/verification.json",
    "report/lv12_learning/study_summary.json",
    "report/lv12_learning/numerical_crosscheck.json",
    "results/lv12_learning_v1/baseline_selection.json",
    "results/lv12_learning_v1/freeze.json",
    "results/lv12_learning_v1/final_evaluation.json",
)
GLOBS = (
    "src/grid_controller/*.py",
    "scripts/*.py",
    "tests/test_*.py",
    "report/lv12_learning/models/seed_*.pt",
)


def submission_files(root=ROOT):
    """Fail on missing required inputs; never walk arbitrary local folders."""
    project = root / "01_Project"
    paths = {project / relative for relative in FILES}
    paths.update(
        root / relative
        for relative in (
            "README.md",
            "00_Documentation/CODE_GUIDE.md",
            "00_Documentation/DEMONSTRATION.qmd",
            "00_Documentation/DEMONSTRATION.html",
        )
    )
    for pattern in GLOBS:
        paths.update(project.glob(pattern))
    missing = [str(path.relative_to(root)) for path in paths if not path.is_file()]
    if missing:
        raise FileNotFoundError(
            f"Build and verify the report first. Missing: {missing}"
        )
    return sorted(paths)


def main():
    from demo import load_study

    load_study()
    files = submission_files()
    output = ROOT / "02_Submission"
    output.mkdir(exist_ok=True)
    archive = output / "grid_controller_code.zip"
    manifest = {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in files
    }
    with ZipFile(archive, "w", compression=ZIP_DEFLATED, compresslevel=9) as bundle:
        for path in files:
            bundle.write(path, "PV_Inverter_Control/" + str(path.relative_to(ROOT)))
        bundle.writestr(
            "PV_Inverter_Control/SUBMISSION_MANIFEST.json",
            json.dumps(manifest, indent=2) + "\n",
        )
    with ZipFile(archive) as bundle:
        if bundle.testzip() is not None:
            raise RuntimeError("ZIP integrity check failed.")
    shutil.copyfile(
        PROJECT / "report/final_draft/report_draft.html", output / "report_draft.html"
    )
    print(f"HTML: {output / 'report_draft.html'}")
    print(
        f"Code: {archive} ({len(files)} project files; {archive.stat().st_size / 1e6:.2f} MB)"
    )


if __name__ == "__main__":
    main()
