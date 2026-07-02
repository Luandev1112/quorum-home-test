"""
main.py
-------
FastAPI application for the Quorum Legislative Data challenge.

Endpoints:
  GET  /legislators          → JSON list of every legislator with yea/nay counts
  GET  /bills                → JSON list of every bill with supporter/opposer counts + sponsor
  POST /generate             → (Re)generate the two output CSV files and return their paths
  GET  /download/legislators → Download legislators-support-oppose-count.csv
  GET  /download/bills       → Download bills-support-oppose-count.csv

Run with:
  uvicorn main:app --reload --port 8000
"""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from .data_processor import DataProcessor
from .models import BillResponse, GenerateResponse, LegislatorResponse

# ------------------------------------------------------------------ #
# Configuration                                                        #
# ------------------------------------------------------------------ #

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "input")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")

# ------------------------------------------------------------------ #
# Lifespan                                                             #
# ------------------------------------------------------------------ #

processor = DataProcessor(DATA_DIR, OUTPUT_DIR)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- startup ---
    processor.load_data()
    processor.generate_output_csvs()
    print(f"✅ Data loaded from: {DATA_DIR}")
    print(f"✅ Output CSVs written to: {OUTPUT_DIR}")

    yield  # application runs here

    # --- shutdown (add cleanup here if needed, e.g. closing DB connections) ---


# ------------------------------------------------------------------ #
# App setup                                                            #
# ------------------------------------------------------------------ #

app = FastAPI(
    title="Quorum Legislative Data API",
    description=(
        "Processes legislators, bills, votes, and vote results to compute "
        "support/oppose statistics per legislator and per bill."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


# ------------------------------------------------------------------ #
# Routes                                                               #
# ------------------------------------------------------------------ #

@app.get(
    "/legislators",
    response_model=list[LegislatorResponse],
    summary="Get all legislators with support/oppose counts",
    tags=["Legislators"],
)
def get_legislators() -> list[LegislatorResponse]:
    """
    Returns every legislator in the dataset alongside the number of bills
    they voted Yea (supported) and Nay (opposed) on.
    """
    return processor.get_legislator_stats()


@app.get(
    "/bills",
    response_model=list[BillResponse],
    summary="Get all bills with supporter/opposer counts and primary sponsor",
    tags=["Bills"],
)
def get_bills() -> list[BillResponse]:
    """
    Returns every bill in the dataset with the total number of legislators
    who supported and opposed it, plus the primary sponsor's name.
    If the sponsor is not found in the dataset the field is set to 'Unknown'.
    """
    return processor.get_bill_stats()


@app.post(
    "/generate",
    response_model=GenerateResponse,
    summary="(Re)generate the output CSV files",
    tags=["Output"],
)
def generate_csvs() -> GenerateResponse:
    """
    Triggers regeneration of both output CSV files:
      - legislators-support-oppose-count.csv
      - bills-support-oppose-count.csv

    Useful if you want to refresh the files after updating the input data
    without restarting the server.
    """
    leg_path, bills_path = processor.generate_output_csvs()
    return GenerateResponse(
        message="Output CSV files generated successfully.",
        legislators_output=leg_path,
        bills_output=bills_path,
    )


@app.get(
    "/download/legislators",
    summary="Download legislators-support-oppose-count.csv",
    tags=["Output"],
)
def download_legislators_csv() -> FileResponse:
    """Download the generated legislators CSV file."""
    path = os.path.join(OUTPUT_DIR, "legislators-support-oppose-count.csv")
    _assert_file_exists(path, "legislators-support-oppose-count.csv")
    return FileResponse(
        path,
        media_type="text/csv",
        filename="legislators-support-oppose-count.csv",
    )


@app.get(
    "/download/bills",
    summary="Download bills-support-oppose-count.csv",
    tags=["Output"],
)
def download_bills_csv() -> FileResponse:
    """Download the generated bills CSV file."""
    path = os.path.join(OUTPUT_DIR, "bills-support-oppose-count.csv")
    _assert_file_exists(path, "bills-support-oppose-count.csv")
    return FileResponse(
        path,
        media_type="text/csv",
        filename="bills-support-oppose-count.csv",
    )


# ------------------------------------------------------------------ #
# Helper                                                               #
# ------------------------------------------------------------------ #

def _assert_file_exists(path: str, filename: str) -> None:
    if not os.path.exists(path):
        raise HTTPException(
            status_code=404,
            detail=f"{filename} not found. Call POST /generate first.",
        )