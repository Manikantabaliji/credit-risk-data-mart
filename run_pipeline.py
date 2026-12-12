"""Run the full pipeline end to end: ingest -> dbt core models -> PD model -> dbt EL mart -> report."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DBT_DIR = ROOT / "dbt"
ENV = {**os.environ, "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"}


def run(cmd: list[str], cwd: Path = ROOT) -> None:
    print(f"\n$ {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, cwd=cwd, env=ENV, check=True)


def main() -> None:
    py = sys.executable
    run([py, "ingest/load_raw.py"])
    run(["dbt", "build", "--profiles-dir", ".", "--exclude", "mart_expected_loss+"], cwd=DBT_DIR)
    run([py, "ml/train_pd_model.py"])
    run(["dbt", "build", "--profiles-dir", ".", "--select", "mart_expected_loss+"], cwd=DBT_DIR)
    run([py, "reports/build_report.py"])
    print("\nDone. Open docs/index.html, or run: streamlit run dashboard/app.py")


if __name__ == "__main__":
    main()
