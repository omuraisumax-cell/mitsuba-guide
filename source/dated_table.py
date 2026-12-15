"""Deterministic validation of the public No.1199 grid; no model output used."""
import re
from unicodedata import normalize

YEN=re.compile(r"([0-9,]+)(万)?円")
EXPECTED_COLS=("令和6年分以前","令和7年分","令和8年分令和9年分","令和10年分以後")

def compact(s): return re.sub(r"\s+","",normalize("NFKC",s))

def expand(rows,width=5):
    """Expand both kinds of HTML span and fail on overlap, holes or unreasonable size."""
    if not 2 <= len(rows) <= 32 or width!=5: raise ValueError("unexpected table structure")
    grid=[[None]*width for _ in rows]
    for ri,row in enumerate(rows):
        j=0
        for cell in row:
            while j<width and grid[ri][j] is not None: j+=1
            h,w,text=cell["rowspan"],cell["colspan"],cell["text"]
            if type(h) is not int or type(w) is not int or not 1<=h<=32 or not 1<=w<=width or ri+h>len(rows) or j+w>width or not isinstance(text,str):
                raise ValueError("invalid cell")
            for i2 in range(ri,ri+h):
                for j2 in range(j,j+w):
                    if grid[i2][j2] is not None: raise ValueError("overlap")
                    grid[i2][j2]=compact(text)
            j+=w
    if any(v is None for row in grid for v in row): raise ValueError("layout hole")
    return grid

def yen(s):
    m=YEN.fullmatch(s)
    if not m: raise ValueError("unrecognized yen string")
    return int(m[1].replace(",",""))*(10_000 if m[2] else 1)

def bands(grid):
    lower=0
    for row in grid[2:]:
        label,*amounts=row
        if "超" not in label: low,high=0,yen(label.removesuffix("以下"))
        elif label.endswith("以下"):
            l,r=label.split("超",1);low,high=yen(l),yen(r.removesuffix("以下"))
        elif label.endswith("超"): low,high=yen(label[:-1]),None
        else: raise ValueError("unrecognized income band")
        if low!=lower or (high is not None and high<=low): raise ValueError("noncontiguous income bands")
        lower=high
        yield low,high,map(yen,amounts),label

def basic_resident(page,year,total_income, ordinary_return_confirmed):
    """Only resident ordinary filing; 2026 transitional and nonresident lanes refused."""
    if ordinary_return_confirmed is not True or type(year) is not int or year not in (2024,2025,2026):
        raise ValueError("unsupported year/filing")
    if type(total_income) is not int or not 0<=total_income<=10**14:
        raise ValueError("invalid total income")
    if page.get("code")!="1199" or page.get("law_as_of")!="2026-04-01" or page.get("url")!="https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1199.htm":
        raise ValueError("unverified source revision")
    tables=page.get("tables",[])
    if len(tables)!=1: raise ValueError("unverified table")
    g=expand(tables[0]["rows"])
    if tuple(g[1][1:])!=EXPECTED_COLS or "合計所得金額" not in g[0][0]:
        raise ValueError("changed rule columns")
    i={2024:0,2025:1,2026:2}[year]
    hits=[(list(amounts)[i],label) for lo,hi,amounts,label in bands(g) if (lo==0 or total_income>lo) and (hi is None or total_income<=hi)]
    if len(hits)!=1: raise ValueError("income band mismatch")
    deduction,label=hits[0]
    return {"year":year,"yen":deduction,"column":EXPECTED_COLS[i],"income_band":label,
            "source_code":page["code"],"url":page["url"],"law_as_of":page["law_as_of"],
            "scope":"居住者の通常の所得税申告。死亡・出国に伴う準確定申告等は対象外。"}
