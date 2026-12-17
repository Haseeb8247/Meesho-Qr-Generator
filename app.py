
from pathlib import Path
from uuid import uuid4

import pandas as pd
from flask import Flask, render_template, request, send_file, url_for
from werkzeug.utils import secure_filename

from meesho_qr_generator import (
    extract_pdf_orders,
    match_with_csv,
    create_printable_pdf,
)

app = Flask(__name__)
import os
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

if os.environ.get("VERCEL"):
    STORAGE_DIR = Path(tempfile.gettempdir())
else:
    STORAGE_DIR = BASE_DIR

UPLOAD_DIR = STORAGE_DIR / "uploads"
OUTPUT_DIR = STORAGE_DIR / "outputs"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024

ALLOWED_PDF = {".pdf"}
ALLOWED_CSV = {".csv"}


def valid_file(filename, allowed_extensions):
    return Path(filename).suffix.lower() in allowed_extensions


@app.route("/", methods=["GET", "POST"])
def index():
    stats = None
    downloads = None
    error = None

    if request.method == "POST":
        pdf_file = request.files.get("pdf_file")
        csv_file = request.files.get("csv_file")

        if not pdf_file or not pdf_file.filename:
            error = "Please upload the Meesho shipping-label PDF."

        elif not csv_file or not csv_file.filename:
            error = "Please upload the Meesho orders CSV."

        elif not valid_file(pdf_file.filename, ALLOWED_PDF):
            error = "The shipping-label file must be a PDF."

        elif not valid_file(csv_file.filename, ALLOWED_CSV):
            error = "The orders file must be a CSV."

        else:
            job_id = uuid4().hex

            pdf_path = UPLOAD_DIR / (
                f"{job_id}_{secure_filename(pdf_file.filename)}"
            )
            csv_path = UPLOAD_DIR / (
                f"{job_id}_{secure_filename(csv_file.filename)}"
            )

            output_pdf = OUTPUT_DIR / f"{job_id}_printable_qr.pdf"
            output_excel = OUTPUT_DIR / f"{job_id}_match_report.xlsx"

            try:
                pdf_file.save(pdf_path)
                csv_file.save(csv_path)

                # Extract AWB and sub-order IDs from each PDF page.
                records = extract_pdf_orders(pdf_path)

                if not records:
                    raise ValueError(
                        "No pages were found in the uploaded PDF."
                    )

                # Match the extracted sub-order IDs against the CSV.
                results = match_with_csv(records, csv_path)

                # Generate the printable QR PDF.
                create_printable_pdf(results, output_pdf)

                # Save the matching report.
                results.to_excel(
                    output_excel,
                    index=False,
                    engine="openpyxl",
                )

                total = len(results)
                awb_count = (
                    results["AWB"].astype(str).str.strip().ne("").sum()
                )
                suborder_count = (
                    results["Sub Order No"]
                    .astype(str).str.strip().ne("").sum()
                )
                packet_count = (
                    results["Packet Id"].astype(str).str.strip().ne("").sum()
                )
                matched_count = (
                    results["Match Result"]
                    .astype(str).str.startswith("MATCHED").sum()
                )

                stats = {
                    "total": int(total),
                    "awb": int(awb_count),
                    "suborders": int(suborder_count),
                    "packets": int(packet_count),
                    "matched": int(matched_count),
                    "unmatched": int(total - matched_count),
                }

                downloads = {
                    "pdf": url_for("download_file", job_id=job_id, kind="pdf"),
                    "excel": url_for(
                        "download_file", job_id=job_id, kind="excel"
                    ),
                }

            except Exception as exc:
                error = str(exc)

            finally:
                # Uploaded files are temporary; generated reports are kept.
                pdf_path.unlink(missing_ok=True)
                csv_path.unlink(missing_ok=True)

    return render_template(
        "index.html",
        stats=stats,
        downloads=downloads,
        error=error,
    )


@app.route("/download/<job_id>/<kind>")
def download_file(job_id, kind):
    # Never accept arbitrary filesystem paths from a URL.
    if not job_id.isalnum():
        return "Invalid job ID", 400

    file_map = {
        "pdf": (
            OUTPUT_DIR / f"{job_id}_printable_qr.pdf",
            "meesho_awb_packet_qr_printable.pdf",
        ),
        "excel": (
            OUTPUT_DIR / f"{job_id}_match_report.xlsx",
            "meesho_awb_packet_qr_match_report.xlsx",
        ),
    }

    if kind not in file_map:
        return "Invalid download type", 404

    path, download_name = file_map[kind]

    if not path.is_file():
        return "File not found or expired", 404

    return send_file(
        path,
        as_attachment=True,
        download_name=download_name,
    )


@app.errorhandler(413)
def file_too_large(_error):
    return render_template(
        "index.html",
        error="File is too large. Maximum upload size is 100 MB.",
        stats=None,
        downloads=None,
    ), 413


if __name__ == "__main__":
    app.run(debug=True)
