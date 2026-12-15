"""NTA year-pinned annual salary-income schedules, before adjustments."""
HOST = "https://www.nta.go.jp"
_BASE = "/taxes/shiraberu/shinkoku/tebiki/"
SRC = {
    2024: (HOST + _BASE + "2024/pdf/001.pdf#page=11", "r6-guide"),
    2025: (HOST + _BASE + "2025/pdf/001.pdf#page=11", "r7-guide"),
    2026: (HOST + "/publication/pamph/gensen/nencho2026/pdf/205.pdf#page=1", "r8-total-income-guide"),
}
R8_SHA256 = "ed0674cc782534e351f5570c33563dc2c4f3674602f3cab13a9069a34dbcb38d"
SCOPE = "所得金額調整控除・給与所得者の特定支出控除の適用前。"
FOOTNOTES = {
    "bucket": "B＝A÷4の千円未満を切り捨て。",
    "scope": SCOPE,
    "positive": "資料の給与がある場合の表。入力0円は給与なしとして0円。",
}
# Each row is (inclusive lower bound, input base, numerator, denominator, offset).
# Upper bound is the next row's lower bound, exclusive; no textual/table fallback.
_COMMON = ((3_600_000, "B", 32, 10, -440_000),
           (6_600_000, "A", 9, 10, -1_100_000),
           (8_500_000, "A", 1, 1, -1_950_000))
ROWS = {
    2024: ((0,"A",0,1,0),(551_000,"A",1,1,-550_000),
           (1_619_000,"A",0,1,1_069_000),(1_620_000,"A",0,1,1_070_000),
           (1_622_000,"A",0,1,1_072_000),(1_624_000,"A",0,1,1_074_000),
           (1_628_000,"B",24,10,100_000),(1_800_000,"B",28,10,-80_000)) + _COMMON,
    2025: ((0,"A",0,1,0),(651_000,"A",1,1,-650_000),
           (1_900_000,"B",28,10,-80_000)) + _COMMON,
    2026: ((0,"A",0,1,0),(741_000,"A",1,1,-740_000),
           (2_191_000,"A",0,1,1_451_000),(2_193_000,"A",0,1,1_453_000),
           (2_196_000,"A",0,1,1_456_000),(2_200_000,"B",28,10,-80_000)) + _COMMON,
}

def salary_step2(year, gross_yen):
    """Return (salary income before adjustments, pinned official page URL)."""
    if type(year) is not int or year not in ROWS:
        raise ValueError("salary_year_not_reviewed")
    if type(gross_yen) is not int or not 0 <= gross_yen <= 10**14:
        raise ValueError("invalid_amount")
    start, base, num, den, offset = next(r for r in reversed(ROWS[year]) if gross_yen >= r[0])
    a = gross_yen if base == "A" else gross_yen // 4000 * 1000
    if year != 2025 and start == 6_600_000 and (a * num) % den:
        raise ValueError("rounding_not_reviewed")
    return a * num // den + offset, SRC[year][0]

def source_record(year):
    """Table cells retain their column/row and scope/rounding exceptions."""
    url, sid = SRC[year]
    if year == 2026:
        digest = R8_SHA256
    else:
        digest = {'r6-guide': '9dae53ac68e71027b302105a02c5867344c8ec16756cf8cc446fdf5a24d9ca0e', 'r7-guide': '9691e822b247dd06925fc05f50b9734f1d2e70bd306ea62804835f7b7c6d2328'}[sid]
    rows = ROWS[year]
    return {"id":sid, "url":url, "sha256":digest, "tax_year":year,
            "law_as_of":None, "effective_from":None, "retrieved_on":"2026-12-14" if year == 2026 else None, "physical_page":1 if year == 2026 else 11, "scope":SCOPE,
            "headers":["給与収入下限（含む）","給与収入上限（含まない）","給与所得の算式"],
            "rows":[{"lower_yen":v[0],"upper_exclusive_yen":rows[i+1][0] if i+1<len(rows) else None,
                     "formula":{"base":v[1],"numerator":v[2],"denominator":v[3],"offset_yen":v[4]},
                     "footnote_ids":["scope"] + (["bucket"] if v[1]=="B" else []) + (["positive"] if i==0 else [])}
                    for i,v in enumerate(rows)], "footnotes":dict(FOOTNOTES)}

def verify_r8_snapshot(raw):
    """Reject changed official bytes and require the p1 row/footnote markers."""
    from hashlib import sha256
    from io import BytesIO
    import unicodedata
    import re
    import pdfplumber
    if type(raw) is not bytes or sha256(raw).hexdigest() != R8_SHA256:
        raise ValueError("r8_pdf_revision_mismatch")
    with pdfplumber.open(BytesIO(raw)) as pdf:
        if len(pdf.pages) != 3:
            raise ValueError("r8_page_count_mismatch")
        page = re.sub(r"\s+", "", unicodedata.normalize("NFKC", pdf.pages[0].extract_text()))
    markers = ("合計所得金額の計算について(令和8年分)", "740,999円以下", "741,000円以上",
               "2,190,999円以下", "2,191,000円以上", "2,193,000円以上", "2,196,000円以上",
               "2,200,000円以上", "3,600,000円以上", "6,600,000円以上", "8,500,000円以上",
               "1,451,000", "1,453,000", "1,456,000",
               "B×2.8-80,000円", "B×3.2-440,000円",
               "所得金額調整控除", "特定支出控除", "1円未満の端数")
    page = page.replace("−","-").replace("－","-")
    missing = [x for x in markers if x not in page]
    if missing:
        raise ValueError("r8_page1_terms_missing: " + repr(missing))
    return source_record(2026)
