from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.api.deps import get_db, require_permission
from app.db.sqlite_store import SQLiteStore, new_uuid_str, utcnow_iso

router = APIRouter(prefix="/api/contacts", tags=["contacts"])

BUYING_COMMITTEE_ROLES = [
    "Economic Buyer",
    "Technical Buyer",
    "Champion",
    "Influencer",
    "Security Decision Maker",
    "Procurement",
    "Executive Sponsor",
    "Unknown",
]


class CreateContactRequest(BaseModel):
    company_id: str
    full_name: str = Field(..., min_length=2)
    job_title: str = "Unknown"
    department: str = "Unknown"
    seniority: str = "Unknown"
    email: Optional[str] = None
    profile_url: Optional[str] = None
    data_source: str = "manual_review"
    verification_status: str = "public_professional"
    buying_committee_role: str = "Unknown"


class UpdateContactRequest(BaseModel):
    job_title: Optional[str] = None
    department: Optional[str] = None
    seniority: Optional[str] = None
    verification_status: Optional[str] = None
    buying_committee_role: Optional[str] = None


@router.get("")
def list_contacts(
    company_id: Optional[str] = Query(default=None),
    _user: dict = Depends(require_permission("contacts:read")),
    store: SQLiteStore = Depends(get_db),
):
    if company_id:
        rows = store.query_all(
            "SELECT ct.*, c.name AS company_name FROM contacts ct JOIN companies c ON ct.company_id = c.id WHERE ct.company_id = ? ORDER BY ct.created_at DESC",
            (company_id,),
        )
    else:
        rows = store.query_all(
            "SELECT ct.*, c.name AS company_name FROM contacts ct JOIN companies c ON ct.company_id = c.id ORDER BY ct.created_at DESC LIMIT 200"
        )
    return {"items": rows, "buying_committee_roles": BUYING_COMMITTEE_ROLES}


@router.post("")
def create_contact(
    body: CreateContactRequest,
    actor: dict = Depends(require_permission("contacts:write")),
    store: SQLiteStore = Depends(get_db),
):
    comp = store.query_one("SELECT id FROM companies WHERE id = ?", (body.company_id,))
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found.")
    if body.buying_committee_role not in BUYING_COMMITTEE_ROLES:
        raise HTTPException(status_code=400, detail="Invalid buying committee role.")

    cid = new_uuid_str()
    now = utcnow_iso()
    store.execute(
        """
        INSERT INTO contacts
        (id, company_id, full_name, job_title, department, seniority, email, profile_url,
         data_source, verification_status, buying_committee_role, last_verified_at, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            cid,
            body.company_id,
            body.full_name.strip(),
            body.job_title,
            body.department,
            body.seniority,
            body.email,
            body.profile_url,
            body.data_source,
            body.verification_status,
            body.buying_committee_role,
            now if body.verification_status == "verified" else None,
            now,
        ),
    )
    if body.buying_committee_role != "Unknown":
        store.execute(
            """
            INSERT OR IGNORE INTO buying_committees (id, company_id, contact_id, role_type, confidence, rationale, created_at)
            VALUES (?, ?, ?, ?, 0.8, 'Assigned via Contact Intelligence', ?)
            """,
            (new_uuid_str(), body.company_id, cid, body.buying_committee_role, now),
        )
    store.add_audit_log(actor["email"], "create_contact", "contact", cid)
    return store.query_one("SELECT * FROM contacts WHERE id = ?", (cid,))


@router.patch("/{contact_id}")
def update_contact(
    contact_id: str,
    body: UpdateContactRequest,
    actor: dict = Depends(require_permission("contacts:write")),
    store: SQLiteStore = Depends(get_db),
):
    existing = store.query_one("SELECT * FROM contacts WHERE id = ?", (contact_id,))
    if not existing:
        raise HTTPException(status_code=404, detail="Contact not found.")
    job_title = body.job_title or existing["job_title"]
    department = body.department or existing["department"]
    seniority = body.seniority or existing["seniority"]
    v_status = body.verification_status or existing["verification_status"]
    bc_role = body.buying_committee_role or existing["buying_committee_role"]
    store.execute(
        """
        UPDATE contacts SET job_title = ?, department = ?, seniority = ?, verification_status = ?, buying_committee_role = ?,
        last_verified_at = CASE WHEN ? = 'verified' THEN ? ELSE last_verified_at END
        WHERE id = ?
        """,
        (job_title, department, seniority, v_status, bc_role, v_status, utcnow_iso(), contact_id),
    )
    store.add_audit_log(actor["email"], "update_contact", "contact", contact_id)
    return store.query_one("SELECT * FROM contacts WHERE id = ?", (contact_id,))
