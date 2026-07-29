"""
Global supplier update pipeline.

Single entry point for updating all supplier data.

Pipeline order:
    1. sync_itlink_final.py         — IT-Link supplier sync
    2. getProducts.py               — DC-Link product download
    3. build_dclink_final_import.py — DC-Link import builder

Only after all scripts finish successfully, the supplier WooCommerce
CSV files are merged into a single output file.

Usage:
    python run_pipeline.py
"""

import csv
import logging
import subprocess
import sys
from pathlib import Path


# =========================
# CONFIGURATION
# =========================

# Scripts to run, in strict order.
# Paths are relative to this file (globalActions/).
PIPELINE: list[str] = [
    "../IT-link/sync_itlink_final.py",
    "../DC-Link/getProducts.py",
    "../DC-Link/build_dclink_final_import.py",
]

# Supplier WooCommerce CSV files to merge.
# Paths are relative to this file (globalActions/).
CSV_FILES: list[str] = [
    "../IT-link/woocommerce_import_itlink_final.csv",
    "../DC-Link/woocommerce_import_dclink_final.csv",
]

# Merged output file name (saved next to this script).
OUTPUT_FILE: str = "woocommerce_import_all.csv"


# =========================
# LOGGING
# =========================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# =========================
# PATH HELPERS
# =========================

def _script_dir() -> Path:
    """Return the directory containing this script."""
    return Path(__file__).resolve().parent


def _resolve(relative_path: str) -> Path:
    """Resolve a path relative to this script's directory."""
    return _script_dir() / relative_path


# =========================
# PIPELINE EXECUTION
# =========================

def run_script(
    script_path: Path,
    step: int,
    total: int,
) -> None:
    """
    Run a single pipeline script and wait for it to finish.

    The script is executed with its own directory as the working
    directory, because the supplier scripts use relative paths
    internally.

    Raises RuntimeError if the script exits with a non-zero code.
    """
    print("=" * 36)
    print(f"Step {step}/{total}")
    print(f"Running {script_path.name}")

    logger.info("Starting script: %s", script_path)

    result = subprocess.run(
        [sys.executable, "-u", str(script_path)],
        cwd=str(script_path.parent),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    # Show the script's own output so progress is visible
    if result.stdout:
        print(result.stdout, end="")

    if result.returncode != 0:
        print("FAILED")
        print(f"Script: {script_path}")
        print(f"Exit code: {result.returncode}")
        if result.stderr:
            print(f"stderr: {result.stderr}")
        if result.stdout:
            print(f"stdout: {result.stdout}")
        raise RuntimeError(
            f"Script {script_path.name} failed with "
            f"exit code {result.returncode}"
        )

    logger.info("Script completed: %s", script_path)
    print("SUCCESS")


def run_merge(step: int, total: int) -> tuple[int, int]:
    """
    Run the CSV merge step.

    Returns (number_of_files, number_of_product_rows).
    """
    print("=" * 36)
    print(f"Step {step}/{total}")
    print("Merging supplier CSV files")

    logger.info("Starting CSV merge")

    csv_paths = [_resolve(p) for p in CSV_FILES]
    output_path = _resolve(OUTPUT_FILE)

    try:
        file_count, product_count = merge_csv_files(
            csv_paths, output_path
        )
    except Exception as e:
        print("FAILED")
        print(f"Error: {e}")
        raise

    logger.info(
        "CSV merge completed: %d files, %d products",
        file_count,
        product_count,
    )
    print("SUCCESS")

    return file_count, product_count


# =========================
# CSV MERGE
# =========================

def read_csv_header(path: Path) -> list[str]:
    """Read and return the header row of a CSV file."""
    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        try:
            return next(reader)
        except StopIteration:
            raise ValueError(
                f"CSV file has no header row: {path}"
            )


def validate_csv_file(
    path: Path,
    expected_header: list[str] | None,
) -> list[str]:
    """
    Validate a supplier CSV file.

    Checks:
      - file exists
      - file is not empty
      - header matches the expected header (if provided)

    Returns the file's header.
    """
    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {path}")

    if path.stat().st_size == 0:
        raise ValueError(f"CSV file is empty: {path}")

    header = read_csv_header(path)

    if expected_header is not None and header != expected_header:
        raise ValueError(
            f"CSV header mismatch in {path}.\n"
            f"Expected: {expected_header}\n"
            f"Found:    {header}"
        )

    return header


def merge_csv_files(
    csv_paths: list[Path],
    output_path: Path,
) -> tuple[int, int]:
    """
    Merge supplier CSV files into a single output file.

    Uses the first file's header. Validates every subsequent file
    has the same header. Skips duplicate headers. Appends all
    product rows.

    All files are validated before any output is written, so a
    validation failure never leaves a partial output file behind.

    Returns (number_of_files, number_of_product_rows).
    """
    if not csv_paths:
        raise ValueError("No CSV files provided for merging.")

    # --- Validate all files first (no partial output on failure) ---
    expected_header: list[str] | None = None
    for path in csv_paths:
        header = validate_csv_file(path, expected_header)
        if expected_header is None:
            expected_header = header

    # --- Write merged output ---
    total_rows = 0
    with output_path.open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(expected_header)

        for path in csv_paths:
            with path.open("r", newline="", encoding="utf-8") as f:
                reader = csv.reader(f)
                next(reader)  # skip this file's header
                for row in reader:
                    writer.writerow(row)
                    total_rows += 1

    return len(csv_paths), total_rows


# =========================
# MAIN
# =========================

def main() -> None:
    """Run the full pipeline and merge."""
    total_steps = len(PIPELINE) + 1  # scripts + merge

    # --- Pipeline scripts ---
    for index, script in enumerate(PIPELINE, start=1):
        run_script(_resolve(script), index, total_steps)

    # --- CSV merge ---
    file_count, product_count = run_merge(total_steps, total_steps)

    # --- Summary ---
    print()
    print("=" * 36)
    print("Finished successfully")
    print(f"Total supplier files: {file_count}")
    print(f"Total products: {product_count}")
    print("Output:")
    print(f"globalActions/{OUTPUT_FILE}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        logger.error("Pipeline aborted: %s", e)
        sys.exit(1)
