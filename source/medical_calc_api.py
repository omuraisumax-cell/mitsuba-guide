"""NTA No.1120; pinned to the separately checked 2025 return instructions."""
SOURCES=(
    "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1120.htm",
    "https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2025/pdf/064.pdf#page=63",
)
def yen(v):
    if type(v) is not int or not 0<=v<=10**10: raise ValueError("invalid yen")
    return v
def medical_deduction(d):
    if not isinstance(d,dict) or set(d)!={"year","gross_income","expenses","eligible_and_no_special_scheme"} or d["year"]!=2025 or d["eligible_and_no_special_scheme"] is not True:
        raise ValueError("confirm verified year and standard deduction only")
    total=yen(d["gross_income"])
    groups=d["expenses"]
    if not isinstance(groups,list) or not 1<=len(groups)<=100: raise ValueError("each reimbursement must be assigned")
    net=0
    for row in groups:
        if not isinstance(row,dict) or set(row)!={"paid","reimbursed"}: raise ValueError("invalid group")
        p,r=yen(row["paid"]),yen(row["reimbursed"])
        net+=max(0,p-r)
    if total<2_000_000 and total%20: raise ValueError("fractional yen threshold not verified")
    threshold=min(100_000,total//20)
    return {"status":"calculated","year":2025,"net_expenses_yen":net,"threshold_yen":threshold,
            "deduction_yen":min(2_000_000,max(0,net-threshold)),"sources":SOURCES,
            "notes":"通常の医療費控除の所得控除額。還付金・減税額ではありません。支出を対象医療費として確定し、補てん対象ごとに入力する前提です。"}
