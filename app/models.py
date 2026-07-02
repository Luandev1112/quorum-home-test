from pydantic import BaseModel


class LegislatorResponse(BaseModel):
    """Represents a legislator with their bill support/oppose counts."""
    id: int
    name: str
    num_supported_bills: int
    num_opposed_bills: int

    class Config:
        json_schema_extra = {
            "example": {
                "id": 400440,
                "name": "Rep. Don Young (R-AK)",
                "num_supported_bills": 3,
                "num_opposed_bills": 1,
            }
        }


class BillResponse(BaseModel):
    """Represents a bill with supporter/opposer counts and primary sponsor name."""
    id: int
    title: str
    supporter_count: int
    opposer_count: int
    primary_sponsor: str

    class Config:
        json_schema_extra = {
            "example": {
                "id": 2952375,
                "title": "H.R. 5591: Rep Management Act",
                "supporter_count": 4,
                "opposer_count": 4,
                "primary_sponsor": "Rep. Don Young (R-AK)",
            }
        }


class GenerateResponse(BaseModel):
    """Response returned after generating output CSV files."""
    message: str
    legislators_output: str
    bills_output: str