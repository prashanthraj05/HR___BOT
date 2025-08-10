# backend/api/routers/employees.py

import os, json
from typing import List, Optional
from fastapi import APIRouter, Query, HTTPException

router = APIRouter()

# Go from .../backend/api/routers/employees.py -> .../backend
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA_FILE = os.path.join(BACKEND_DIR, "data", "employees.json")

if not os.path.exists(DATA_FILE):
    print(f"⚠️ employees.json not found at: {DATA_FILE}")

try:
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        RAW = json.load(f)
    EMPLOYEES = RAW["employees"] if isinstance(RAW, dict) and "employees" in RAW else RAW
except Exception as e:
    EMPLOYEES = []
    print("⚠️ Could not load employees.json:", e)


@router.get("")
def list_employees(
    name: Optional[str] = Query(None, description="Substring match on name (case-insensitive)"),
    skill: Optional[str] = Query(None, description="Filter by skill (case-insensitive)"),
    domain: Optional[str] = Query(None, description="Filter by domain (case-insensitive)"),
    availability: Optional[str] = Query(None, description="Filter by availability: available|busy"),
    min_experience: Optional[int] = Query(None, ge=0, description="Minimum years of experience"),
    max_experience: Optional[int] = Query(None, ge=0, description="Maximum years of experience"),
) -> List[dict]:
    data = EMPLOYEES or []

    def matches(emp: dict) -> bool:
        if name and name.lower() not in emp.get("name", "").lower():
            return False
        if availability and emp.get("availability", "").lower() != availability.lower():
            return False
        if min_experience is not None and int(emp.get("experience_years", 0)) < min_experience:
            return False
        if max_experience is not None and int(emp.get("experience_years", 0)) > max_experience:
            return False
        if skill:
            skills = [s.lower() for s in emp.get("skills", [])]
            if skill.lower() not in skills:
                return False
        if domain:
            domains = [d.lower() for d in emp.get("domains", [])]
            if domain.lower() not in domains:
                return False
        return True

    return [e for e in data if matches(e)]


@router.get("/{employee_id}")
def get_employee(employee_id: int) -> dict:
    for e in (EMPLOYEES or []):
        if int(e.get("id", -1)) == employee_id:
            return e
    raise HTTPException(status_code=404, detail="Employee not found")