"""
data_processor.py
-----------------
Loads the four legislative CSV files and computes:
  - Per-legislator: how many bills they supported (yea) vs. opposed (nay)
  - Per-bill: how many legislators supported / opposed it, and who the primary sponsor is

Time complexity (see write-up in README):
  Load phase  → O(L + B + V + VR)   one pass over each file
  Count phase → O(VR)               one pass over vote_results
  Output      → O(L + B)
  Overall     → O(L + B + V + VR)   i.e. linear in total input size
"""

import csv
import os
from collections import defaultdict
from typing import Optional

from .models import BillResponse, LegislatorResponse

# vote_type constants defined by the challenge spec
YEA = 1
NAY = 2


class DataProcessor:
    def __init__(self, data_dir: str, output_dir: str):
        self.data_dir = data_dir
        self.output_dir = output_dir

        # Primary lookup tables built from CSV files
        self._legislators: dict[int, str] = {}            # id -> name
        self._bills: dict[int, dict] = {}                 # id -> {title, primary_sponsor_id}
        self._votes: dict[int, int] = {}                  # vote_id -> bill_id

        # Aggregated counters, computed in one pass over vote_results
        self._legislator_supported: dict[int, int] = defaultdict(int)
        self._legislator_opposed: dict[int, int] = defaultdict(int)
        self._bill_supporters: dict[int, int] = defaultdict(int)
        self._bill_opposers: dict[int, int] = defaultdict(int)

        self._loaded = False

    # ------------------------------------------------------------------ #
    # Public interface                                                      #
    # ------------------------------------------------------------------ #

    def load_data(self) -> None:
        """Read all four CSV files and build aggregated counts."""
        self._load_legislators()
        self._load_bills()
        self._load_votes()
        self._process_vote_results()
        self._loaded = True

    def get_legislator_stats(self) -> list[LegislatorResponse]:
        """Return one LegislatorResponse per legislator (including those with 0 votes)."""
        self._ensure_loaded()
        return [
            LegislatorResponse(
                id=leg_id,
                name=name,
                num_supported_bills=self._legislator_supported[leg_id],
                num_opposed_bills=self._legislator_opposed[leg_id],
            )
            for leg_id, name in self._legislators.items()
        ]

    def get_bill_stats(self) -> list[BillResponse]:
        """Return one BillResponse per bill, resolving the primary sponsor name."""
        self._ensure_loaded()
        bill_responses = []

        for bill_id, data in self._bills.items():
            print("bill_id:", bill_id)
            print("data:", data)

            bill_response = BillResponse(
                id=bill_id,
                title=data["title"],
                supporter_count=self._bill_supporters[bill_id],
                opposer_count=self._bill_opposers[bill_id],
                primary_sponsor=self._resolve_sponsor(data["primary_sponsor_id"]),
            )

            bill_responses.append(bill_response)
        return bill_responses

    def generate_output_csvs(self) -> tuple[str, str]:
        """
        Write the two output CSV files to self.output_dir.
        Returns a tuple of (legislators_path, bills_path).
        """
        self._ensure_loaded()
        os.makedirs(self.output_dir, exist_ok=True)

        leg_path = os.path.join(self.output_dir, "legislators-support-oppose-count.csv")
        bills_path = os.path.join(self.output_dir, "bills-support-oppose-count.csv")

        self._write_legislators_csv(leg_path)
        self._write_bills_csv(bills_path)

        return leg_path, bills_path

    # ------------------------------------------------------------------ #
    # Private: loading                                                     #
    # ------------------------------------------------------------------ #

    def _load_legislators(self) -> None:
        for row in self._read_csv("legislators.csv"):
            self._legislators[int(row["id"])] = row["name"]

    def _load_bills(self) -> None:
        for row in self._read_csv("bills.csv"):
            raw_sponsor = row.get("sponsor_id", "").strip()
            self._bills[int(row["id"])] = {
                "title": row["title"],
                "primary_sponsor_id": int(raw_sponsor) if raw_sponsor else None,
            }

    def _load_votes(self) -> None:
        for row in self._read_csv("votes.csv"):
            self._votes[int(row["id"])] = int(row["bill_id"])

    def _process_vote_results(self) -> None:
        """
        Single linear pass over vote_results.csv.
        Each row maps legislator → vote → bill, then increments the right counter.
        """
        for row in self._read_csv("vote_results.csv"):
            legislator_id = int(row["legislator_id"])
            vote_id = int(row["vote_id"])
            vote_type = int(row["vote_type"])

            # Gracefully skip orphaned vote_results (vote_id not in votes.csv)
            bill_id = self._votes.get(vote_id)
            if bill_id is None:
                continue

            if vote_type == YEA:
                self._legislator_supported[legislator_id] += 1
                self._bill_supporters[bill_id] += 1
            elif vote_type == NAY:
                self._legislator_opposed[legislator_id] += 1
                self._bill_opposers[bill_id] += 1

    # ------------------------------------------------------------------ #
    # Private: writing output                                              #
    # ------------------------------------------------------------------ #

    def _write_legislators_csv(self, path: str) -> None:
        fieldnames = ["id", "name", "num_supported_bills", "num_opposed_bills"]
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for leg in self.get_legislator_stats():
                writer.writerow(leg.model_dump())

    def _write_bills_csv(self, path: str) -> None:
        fieldnames = ["id", "title", "supporter_count", "opposer_count", "primary_sponsor"]
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for bill in self.get_bill_stats():
                writer.writerow(bill.model_dump())

    # ------------------------------------------------------------------ #
    # Private: helpers                                                     #
    # ------------------------------------------------------------------ #

    def _read_csv(self, filename: str):
        """Yield each row as a dict from a CSV in self.data_dir."""
        path = os.path.join(self.data_dir, filename)
        with open(path, newline="", encoding="utf-8") as f:
            yield from csv.DictReader(f)

    def _resolve_sponsor(self, sponsor_id: Optional[int]) -> str:
        """Return the legislator name for sponsor_id, or 'Unknown' if not found."""
        if sponsor_id is None:
            return "Unknown"
        return self._legislators.get(sponsor_id, "Unknown")

    def _ensure_loaded(self) -> None:
        if not self._loaded:
            raise RuntimeError("DataProcessor.load_data() must be called before querying results.")