"""Verified arithmetic only; never determines eligibility or statutory-heir count."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Calculation:
    yen: int
    source_code: str
    formula: str

def _yen(value):
    if type(value) is not int or not 0 <= value <= 10**14:
        raise ValueError("Amounts must be non-negative whole yen")
    return value

def medical_deduction(total_income, matched_costs):
    """Totals in yen; pair each eligible expense with its reimbursement."""
    income=_yen(total_income)
    net=sum(max(0,_yen(cost)-_yen(insurance)) for cost,insurance in matched_costs)
    if income < 2_000_000 and income % 20:
        raise ValueError("This input requires a rounding rule outside this prototype")
    threshold=min(100_000,income//20)
    answer=min(2_000_000,max(0,net-threshold))
    return Calculation(answer,"1120",f"min(2,000,000, max(0, {net:,} - {threshold:,}))")

def inheritance_basic_deduction(year, statutory_heirs):
    """Formula from 2015. The user confirms the count independently."""
    if type(year) is not int or not 2015 <= year <= 2026:
        raise ValueError("Unsupported succession year")
    if type(statutory_heirs) is not int or not 0 <= statutory_heirs <= 1000:
        raise ValueError("Invalid statutory heir count")
    return Calculation(30_000_000+6_000_000*statutory_heirs,"4152",f"30,000,000 + 6,000,000 × {statutory_heirs}")
