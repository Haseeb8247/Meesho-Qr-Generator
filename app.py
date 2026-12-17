import os
import base64

from pathlib import Path
from tempfile import TemporaryDirectory

from flask import Flask, render_template, request, make_response

from meesho_qr_generator import (
    extract_pdf_orders,
    match_with_csv,
    create_printable_pdf,
)

app = Flask(__name__)

app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024

ALLOWED_PDF = {".pdf"}
ALLOWED_CSV = {".csv"}


# Check file extension
def valid_file(filename, allowed_extensions):
    return Path(filename).suffix.lower() in allowed_extensions


# Convert generated file into downloadable browser data
def create_data_url(file_path, mime_type):

    file_data = file_path.read_bytes()

    encoded_data = base64.b64encode(file_data).decode("ascii")

    return f"data:{mime_type};base64,{encoded_data}"


@app.route("/", methods=["GET", "POST"])
def index():

    stats = None
    downloads = None
    error = None

    if request.method == "POST":

        pdf_file = request.files.get("pdf_file")
        csv_file = request.files.get("csv_file")

        # Validate uploaded files
        if not pdf_file or not pdf_file.filename:

            error = "Please upload the shipping-label PDF."

        elif not csv_file or not csv_file.filename:

            error = "Please upload the orders CSV."

        elif not valid_file(pdf_file.filename, ALLOWED_PDF):

            error = "The shipping-label file must be a PDF."

        elif not valid_file(csv_file.filename, ALLOWED_CSV):

            error = "The orders file must be a CSV."

        else:

            try:

                # Create a separate temporary folder for every request
                with TemporaryDirectory() as temp_folder:

                    temp_dir = Path(temp_folder)

                    pdf_path = temp_dir / "shipping_labels.pdf"
                    csv_path = temp_dir / "orders.csv"

                    output_pdf = temp_dir / "printable_qr.pdf"
                    output_excel = temp_dir / "match_report.xlsx"

                    # Save uploaded files
                    pdf_file.save(pdf_path)
                    csv_file.save(csv_path)

                    # Extract PDF records
                    records = extract_pdf_orders(pdf_path)

                    if not records:
                        raise ValueError(
                            "No pages were found in the uploaded PDF."
                        )

                    # Match records with CSV
                    results = match_with_csv(records, csv_path)

                    # Generate printable QR PDF
                    create_printable_pdf(results, output_pdf)

                    # Generate Excel report
                    results.to_excel(
                        output_excel,
                        index=False,
                        engine="openpyxl",
                    )

                    # Calculate statistics
                    total = len(results)

                    awb_count = (
                        results["AWB"]
                        .fillna("")
                        .astype(str)
                        .str.strip()
                        .ne("")
                        .sum()
                    )

                    suborder_count = (
                        results["Sub Order No"]
                        .fillna("")
                        .astype(str)
                        .str.strip()
                        .ne("")
                        .sum()
                    )

                    packet_count = (
                        results["Packet Id"]
                        .fillna("")
                        .astype(str)
                        .str.strip()
                        .ne("")
                        .sum()
                    )

                    matched_count = (
                        results["Match Result"]
                        .astype(str)
                        .str.startswith("MATCHED")
                        .sum()
                    )

                    stats = {
                        "total": int(total),
                        "awb": int(awb_count),
                        "suborders": int(suborder_count),
                        "packets": int(packet_count),
                        "matched": int(matched_count),
                        "unmatched": int(total - matched_count),
                    }

                    # Send generated files directly to browser
                    downloads = {
                        "pdf": create_data_url(
                            output_pdf,
                            "application/pdf",
                        ),

                        "excel": create_data_url(
                            output_excel,
                            "application/vnd.openxmlformats-"
                            "officedocument.spreadsheetml.sheet",
                        ),
                    }

                # Temporary files are automatically deleted here

            except Exception:

                app.logger.exception("QR generation failed")

                error = "Unable to process the supplied files."
                stats = None
                downloads = None

    html = render_template(
        "index.html",
        stats=stats,
        downloads=downloads,
        error=error,
    )

    # Prevent oversized responses on Vercel
    if os.environ.get("VERCEL"):

        if len(html.encode("utf-8")) > 4_400_000:

            html = render_template(
                "index.html",
                stats=None,
                downloads=None,
                error=(
                    "Generated files exceed the Vercel response limit. "
                    "Please process a smaller batch."
                ),
            )

    response = make_response(html)

    # Prevent caching of generated order documents
    response.headers["Cache-Control"] = "no-store"

    return response


@app.errorhandler(413)
def file_too_large(_error):

    return render_template(
        "index.html",
        error="Uploaded files exceed the permitted size.",
        stats=None,
        downloads=None,
    ), 413


if __name__ == "__main__":
    app.run(debug=True)
