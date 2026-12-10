"""Execute the report notebook once, then render its saved outputs with Quarto."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import nbformat
from nbclient import NotebookClient
from jupyter_client import KernelManager

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--quarto", default="quarto", help="Path to the Quarto executable."
    )
    parser.add_argument(
        "--render-only",
        action="store_true",
        help="Render existing saved notebook outputs.",
    )
    args = parser.parse_args()
    quarto = shutil.which(args.quarto)
    if quarto is None:
        parser.error("Install Quarto, or provide --quarto /path/to/quarto.")
    output = ROOT / "report/final_draft"
    output.mkdir(parents=True, exist_ok=True)
    notebook_path = ROOT / "notebooks/04_project_report.ipynb"
    notebook = nbformat.read(notebook_path, as_version=4)
    # Use this interpreter, not a machine-specific kernel stored in the notebook.
    manager = KernelManager(kernel_name="python3")
    manager.kernel_spec.argv = [
        sys.executable,
        "-m",
        "ipykernel_launcher",
        "-f",
        "{connection_file}",
    ]
    os.environ.setdefault("MPLCONFIGDIR", str(ROOT / "results/.matplotlib"))
    if not args.render_only:
        with tempfile.TemporaryDirectory(prefix="grid-jupyter-") as runtime:
            os.environ["JUPYTER_RUNTIME_DIR"] = runtime
            client = NotebookClient(
                notebook,
                km=manager,
                timeout=180,
                resources={"metadata": {"path": str(ROOT)}},
            )
            try:
                client.execute()
            finally:
                if manager.has_kernel:
                    manager.shutdown_kernel(now=True)
        nbformat.write(notebook, notebook_path)
    for cell in notebook.cells:
        if cell.cell_type == "code" and cell.source.strip():
            if cell.execution_count is None or any(
                output.output_type == "error" for output in cell.outputs
            ):
                raise ValueError(
                    "Execute every report cell successfully before rendering."
                )
    subprocess.run(
        [
            quarto,
            "render",
            notebook_path.name,
            "--to",
            "html",
            "--no-execute",
            "--output",
            "report_draft.html",
        ],
        cwd=notebook_path.parent,
        check=True,
    )
    shutil.move(
        str(notebook_path.with_name("report_draft.html")), output / "report_draft.html"
    )
    rendered = output / "report_draft.html"
    rendered.write_text(
        "\n".join(line.rstrip() for line in rendered.read_text().splitlines()) + "\n"
    )
    print(f"Report with saved outputs: {output / 'report_draft.html'}")


if __name__ == "__main__":
    main()
