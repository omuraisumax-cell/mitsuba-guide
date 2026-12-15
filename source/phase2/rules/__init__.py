"""Deterministic, bounded national income tax rules, 2024–2026."""
NTA="https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/"
FY8="https://www.nta.go.jp/users/gensen/2026kiso/index.htm"
FY7="https://www.nta.go.jp/users/gensen/2025kiso/index.htm"
REQ={
"basic":("total_income_yen",),
"salary":("gross_salary_yen",),
"dependent":("age_years","total_income_yen","qualifying_relative_confirmed"),
"spouse":("taxpayer_total_income_yen","spouse_total_income_yen","spouse_age_years","qualifying_spouse_confirmed"),
"special_relative":("age_years","total_income_yen","qualifying_relative_confirmed"),
"medical":("total_income_yen","expenses","eligible_and_no_special_scheme"),
"rate":("taxable_income_yen",),
"filing":("gross_salary_yen","other_income_yen","single_employer_withholding_confirmed","no_other_filing_trigger_confirmed"),
}
CODE=dict(zip(REQ,("1199","1410","1180","1191","1177","1120","2260","1900")))
TH={2024:480_000,2025:580_000,2026:620_000}
def source(code):
    return {"code":code,"url":NTA+code+".htm"}
def yen(v):
    if type(v) is not int or not 0<=v<=10**14: raise ValueError("invalid_amount")
    return v
def age(v):
    if type(v) is not int or not 0<=v<=130: raise ValueError("invalid_age")
    return v
def flag(f,k):
    if f[k] is not True: raise ValueError("conditions_not_confirmed")
def rows(x,table):
    return next(v for lim,v in table if x<=lim)
def basic(y,f):
    n=yen(f["total_income_yen"])
    if n<=23_500_000:
        amount=rows(n,((1_320_000,950_000),(3_360_000,880_000),(4_890_000,680_000),(6_550_000,630_000),(23_500_000,580_000))) if y==2025 else rows(n,((4_890_000,1_040_000),(6_550_000,670_000),(23_500_000,620_000))) if y==2026 else 480_000
    else:
        amount=rows(n,((24_000_000,480_000),(24_500_000,320_000),(25_000_000,160_000),(10**14,0)))
    return {"deduction_yen":amount}
def salary(y,f):
    n=yen(f["gross_salary_yen"])
    from phase2.corpus.core_expansion_salary import salary_step2
    result,_=salary_step2(y,n)
    out={"salary_income_before_adjustments_yen":result,"salary_deduction_yen":n-result,
         "scope":"所得金額調整控除・特定支出控除の適用前。"}
    minimum={2024:550_000,2025:650_000,2026:740_000}[y]
    if n<minimum: out["nominal_minimum_deduction_yen"]=minimum
    return out
def dependent(y,f):
    n=yen(f["total_income_yen"]); a=age(f["age_years"]);flag(f,"qualifying_relative_confirmed")
    if n>TH[y] or a<16: amount=0
    elif a>=70:
        if type(f.get("co_resident_parent")) is not bool: raise ValueError("co_resident_parent_required")
        amount=580_000 if f["co_resident_parent"] else 480_000
    else: amount=630_000 if 19<=a<23 else 380_000
    return {"deduction_yen":amount,"dependent_income_limit_yen":TH[y]}
def spouse(y,f):
    n=yen(f["taxpayer_total_income_yen"]);p=yen(f["spouse_total_income_yen"]);a=age(f["spouse_age_years"]);flag(f,"qualifying_spouse_confirmed")
    if n>10_000_000 or p>1_330_000: return {"deduction_yen":0,"kind":"none"}
    col=0 if n<=9_000_000 else 1 if n<=9_500_000 else 2
    if p<=TH[y]:
        amounts=(48,32,16) if a>=70 else (38,26,13); kind="ordinary"
    else:
        amounts=rows(p,((950000,(38,26,13)),(1000000,(36,24,12)),(1050000,(31,21,11)),(1100000,(26,18,9)),(1150000,(21,14,7)),(1200000,(16,11,6)),(1250000,(11,8,4)),(1300000,(6,4,2)),(1330000,(3,2,1))))
        kind="special"
    return {"deduction_yen":amounts[col]*10_000,"kind":kind}
def special_relative(y,f):
    if y==2024: return {"deduction_yen":0,"kind":"not_enacted"}
    n=yen(f["total_income_yen"]);a=age(f["age_years"]);flag(f,"qualifying_relative_confirmed")
    if not 19<=a<23 or n<=TH[y] or n>1_230_000: amount=0
    else: amount=rows(n,((850000,63),(900000,61),(950000,51),(1000000,41),(1050000,31),(1100000,21),(1150000,11),(1200000,6),(1230000,3)))*10_000
    return {"deduction_yen":amount}
def medical(y,f):
    n=yen(f["total_income_yen"]);flag(f,"eligible_and_no_special_scheme")
    groups=f["expenses"]
    if type(groups) is not list or not 1<=len(groups)<=100: raise ValueError("grouped_expenses_required")
    net=0
    for g in groups:
        if type(g) is not dict or set(g)!={"paid","reimbursed"}: raise ValueError("grouped_expenses_required")
        net+=max(0,yen(g["paid"])-yen(g["reimbursed"]))
    if n<2_000_000 and n%20: raise ValueError("rounding_not_reviewed")
    t=min(n//20,100_000)
    return {"deduction_yen":min(2_000_000,max(0,net-t)),"net_expenses_yen":net,"threshold_yen":t}
def rate(y,f):
    raw=yen(f["taxable_income_yen"])
    n=raw//1000*1000
    r,d=rows(n,((1949000,(5,0)),(3299000,(10,97500)),(6949000,(20,427500)),(8999000,(23,636000)),(17999000,(33,1536000)),(39999000,(40,2796000)),(10**14,(45,4796000))))
    return {"marginal_rate_percent":r,"quick_deduction_yen":d,"regular_tax_before_credits_yen":n*r//100-d,"rounded_taxable_income_yen":n,"scope":"総合課税の通常税額のみ。税額控除、復興特別所得税、住民税、分離課税、高額所得の特例は含まない。"}
def filing(y,f):
    n=yen(f["gross_salary_yen"]);o=yen(f["other_income_yen"])
    flag(f,"single_employer_withholding_confirmed");flag(f,"no_other_filing_trigger_confirmed")
    return {"filing_trigger_applies":n>20_000_000 or o>200_000,"scope":"給与が1か所で全額源泉徴収対象。還付申告、他の申告事由、住民税を判定しない。別の理由で確定申告する場合は20万円以下の所得も原則申告。"}
HANDLERS={k:globals()[k] for k in REQ}
def evaluate(topic,year,facts):
    if type(topic) is not str or topic not in REQ:
        return {"status":"hold","topic":None,"year":None,"sources":[],"reason":"unsupported_topic"}
    out={"topic":topic,"year":year if type(year) is int else None,"sources":[source(CODE[topic])]}
    if topic=="salary" and type(year) is int and year in TH:
        from phase2.corpus.core_expansion_salary import source_record
        sr=source_record(year)
        out["sources"].append({"code":"salary_table","title":"国税庁・年分別の給与所得計算表",
                               "url":sr["url"],"page":sr["physical_page"],"year":year,
                               "source_sha256":sr["sha256"]})
    if topic=="spouse": out["sources"].append(source("1195"))
    if topic in ("basic","salary","dependent","spouse","special_relative"):
        if year==2026: out["sources"].append({"code":"R8","url":FY8})
        elif year==2025 or (year==2024 and topic=="special_relative"): out["sources"].append({"code":"R7","url":FY7})
    if type(year) is not int or year not in TH: return out|{"status":"hold","reason":"unsupported_year"}
    if type(facts) is not dict: return out|{"status":"hold","reason":"invalid_facts"}
    required=[k for k in ("resident_ordinary",)+REQ[topic] if k not in facts]
    if topic=="special_relative" and year==2024: required=[k for k in required if k=="resident_ordinary"]
    if required: return out|{"status":"hold","reason":"missing_facts","required":required}
    if facts["resident_ordinary"] is not True: return out|{"status":"hold","reason":"ordinary_resident_scope_not_confirmed"}
    try:
        return out|{"status":"answered","result":HANDLERS[topic](year,facts)}
    except ValueError as exc:
        reason=str(exc)
        return out|{"status":"hold","reason":reason}|({"required":["co_resident_parent"]} if reason=="co_resident_parent_required" else {})
