"""Conservative slot extraction and deterministic citation/rule routing."""
import re
import unicodedata
from urllib.parse import urlsplit

TOPICS = {
 "special_relative": r"特定親族(?:特別控除)?",
 "spouse": r"配偶者(?:特別)?控除|(?:妻|夫|配偶者).{0,20}(?:控除|所得|年収)",
 "dependent": r"扶養控除|特定扶養親族",
 "basic": r"基礎控除",
 "medical": r"医療費控除|セルフメディケーション|(?:病院代|通院費|治療費).{0,14}(?:医療費|控除|差し引|税金)|(?:医療費|病院代).{0,14}控除",
 "filing": r"確定申告.{0,14}(?:要否|必要|不要|しなく)|(?:申告|確定申告).{0,12}(?:いり|しないと|いる|すべき)|副業.{0,12}(?:20万円|申告)",
 "salary": r"給与所得控除|給与所得の(?:金額|額|計算)|給与所得(?:金額|額)(?:は|を|の計算)|給与所得はいくら",
 "rate": r"所得税率|所得税の税率|速算表|課税所得(?:の|にかかる|に係る)税率",
}
LABEL = {
 "basic":"基礎控除","salary":"給与所得控除","dependent":"扶養控除","spouse":"配偶者控除・配偶者特別控除",
 "special_relative":"特定親族特別控除","medical":"医療費控除","rate":"所得税率","filing":"確定申告の要否"}
PROMPTS={
 "year":"何年分の所得税ですか？ 例：令和7年分。",
 "total_income_yen":"合計所得金額はいくらですか？ 給与の額面ではありません。「合計所得金額 130万円」のように教えてください。",
 "gross_salary_yen":"税引き前の給与収入の合計はいくらですか？ 「給与収入 350万円」のように教えてください。",
 "taxable_income_yen":"所得控除を差し引いた後の課税所得はいくらですか？ 「課税所得 330万円」のように教えてください。",
 "age_years":"対象の親族は、その年の12月31日時点で何歳ですか？ 亡くなるなど例外のある場合はその旨だけ教えてください。",
 "spouse_age_years":"配偶者はその年の12月31日時点で何歳ですか？",
 "taxpayer_total_income_yen":"納税者本人の合計所得金額はいくらですか？ 「本人の合計所得金額 700万円」のように教えてください。",
 "spouse_total_income_yen":"配偶者の合計所得金額はいくらですか？ 「配偶者の合計所得金額 100万円」のように教えてください。",
 "other_income_yen":"給与・退職所得以外の所得の合計はいくらですか？ 副業は売上ではなく、必要経費などを差し引いた所得です。",
 "qualifying_relative_confirmed":"対象は生計を一にする親族で、事業専従者などの除外条件には当たらない、という前提でよいですか？",
 "co_resident_parent":"納税者本人または配偶者の直系尊属で、同居を常況としている方ですか？",
 "qualifying_spouse_confirmed":"婚姻届を出した配偶者と生計を一にし、事業専従者などの除外条件には当たらない、という前提でよいですか？",
 "expenses":"年内に支払った対象医療費と、その支出に対応する補てん額を教えてください。複数の支出にまたがる場合は下の計算欄で分けて入力できます。",
 "eligible_and_no_special_scheme":"対象となる医療費を集計済みで、通常の医療費控除を選ぶ、という前提でよいですか？",
 "single_employer_withholding_confirmed":"給与の支払先は1か所で、給与の全額が源泉徴収の対象ですか？",
 "no_other_filing_trigger_confirmed":"副業以外の申告理由（医療費控除の還付申告、年末調整されていない給与など）はありますか？",
 "resident_ordinary":"国内の居住者の通常の所得税申告ですか？ 死亡や出国に伴う準確定申告ではありませんか？",
 "amount_kind":"その金額は給与収入（額面）、合計所得金額、課税所得のどれですか？",
}
TOPIC_RE={k:re.compile(p) for k,p in TOPICS.items()}
YEAR_RE=re.compile(r"(?:令和\s*([678])|(?<!\d)(202[456]))\s*年(?:分|度)?")
YEARTOKEN=re.compile(r"(?:(?:令和|平成|昭和)\s*(?:元|\d{1,2})|(?<!\d)(?:19|20)\d{2})\s*年(?:分|度)?")
MONEY=r"([0-9][0-9,]*(?:\.[0-9]+)?(?:万(?:[0-9][0-9,]*千)?(?:[0-9][0-9,]*)?|千)?(?:円|万円))"
AMOUNT_PATTERNS={
 "taxpayer_total_income_yen":r"本人(?:の)?(?:合計所得金額|合計所得)",
 "spouse_total_income_yen":r"(?:配偶者|妻|夫)(?:の)?(?:合計所得金額|合計所得)",
 "total_income_yen":r"(?:合計所得金額|合計所得|総所得金額等)",
 "gross_salary_yen":r"(?:給与収入の合計|給与収入金額|給与収入|給与の額面|額面の給与|給与の収入|給与の年収|年収)",
 "taxable_income_yen":r"(?:課税所得|課税される所得金額)",
 "other_income_yen":r"(?:給与(?:・退職所得)?以外(?:の)?所得|副業(?:の)?所得|副業で得た所得|その他(?:の)?所得)",
}
RELATION_AMOUNTS=("taxpayer_total_income_yen","spouse_total_income_yen")
SCOPE_BAD=re.compile(r"非居住|準確定申告|死亡|相続した|出国|転出|二重居住|国外居住|外国居住|海外居住|年末調整の計算|住民税の計算|法人税")
CROSS_SCOPE=re.compile(r"住民税|社会保険|健康保険|厚生年金|減税|給付|税額控除|住宅ローン控除")
ELIGIBILITY_UNKNOWN=re.compile(r"(?:専従者|生計|婚姻|居住).{0,12}(?:不明|わから|未確認|か不明)|その他の条件.{0,5}(?:不明|わから)")
COMPARE_ANY=re.compile(r"それぞれ|場合[ABC]|比較|一方|または|もしくは|[、,]別の")
AFFECTS=re.compile(r"とは|仕組み|制度の概要|どういう制度|一般に|どんな制度")
SAFE_CONFIRM=re.compile(r"^(?:はい|そうです|その前提で|はい[、。]その前提で|満たします|確認済み)[。 ]*$")
NEGATIVE_RE=re.compile(r"ない|ではない|当たらない|違う|該当しない|満たさない")
MIN_YEAR=2024
MAX_YEAR=2026

def normal(s):
    return unicodedata.normalize("NFKC",s).strip()

def years_in(s):
    return [int(r)+2018 if r else int(y) for r,y in YEAR_RE.findall(s)]

def money(s):
    from decimal import Decimal, InvalidOperation
    s=s.replace(",","").removesuffix("円")
    try:
        if "万" in s:
            a,b=s.split("万",1)
            value=Decimal(a)*10000
            if "千" in b:
                c,b=b.split("千",1);value+=Decimal(c)*1000
            if b: value+=Decimal(b)
        elif "千" in s:
            a,b=s.split("千",1);value=Decimal(a)*1000+(Decimal(b) if b else 0)
        else: value=Decimal(s)
    except (InvalidOperation, ValueError):
        return None
    return int(value) if value.is_finite() and value==int(value) and 0<=value<=10**11 else None

def topic_of(s):
    hit=[k for k,rx in TOPIC_RE.items() if rx.search(s)]
    if "special_relative" in hit and "dependent" in hit:
        return "multiple"
    return hit[0] if len(hit)==1 else ("multiple" if hit else None)

def put(out,key,values):
    vals={x for x in values if x is not None}
    if len(vals)>1: out[key]=None
    elif vals: out[key]=next(iter(vals))

def age_values(s, key):
    if key=="spouse_age_years":
        return [int(x) for x in re.findall(r"(?:配偶者|妻|夫)(?:は|が|の年齢は|の年齢[:：]?|の年齢が|[:：])?\s*(\d{1,3})\s*歳",s)]
    if re.search(r"(?:自分|本人|私は).{0,8}\d{1,3}\s*歳",s) and not re.search(r"(?:子|親族|父|母|息子|娘).{0,8}\d{1,3}\s*歳",s):
        return []
    # Never treat a threshold or possible alternative as the person's age.
    return [int(x) for x in re.findall(r"(?<!\d)(\d{1,3})\s*歳(?!\s*(?:以上|以下|未満|超|から|まで))",s)]


_NO_MEDICAL_CHANGE=object()
_PAID=r"(?:対象医療費|対象費用|支払った医療費|医療費|実際の支払額|支払額)"
_REIMB=r"(?:補てん額|補填額|補てん金|補填金|補てん|補填|保険金|給付金)"
_SEP=r"(?:の合計(?:は|が)?|は|が|を|[:：=])?\s*"
_MATCHING=r"同じ支出|その支出|この支出|その医療費|対応する(?:補てん|補填|保険金|給付金)|対象費用に対する給付|対象の医療費に対応"
_REVISION=r"訂正|修正|変更|ではなく|じゃなく|ではなかった|でした|にして|でしたが"
_AMBIG_GROUP=r"それぞれ|[AB]\s*(?:の|分|[:：])|(?:別|他)の(?:支出|医療費|費用|入院|治療)|(?:複数|2件|二件|二つ|2つ)の(?:支出|医療費|費用|入院|治療)|合算|ケース|シナリオ"
def _medical_groups(text,old):
    paid=[money(x) for x in re.findall(_PAID+_SEP+MONEY,text)]
    reimb=[money(x) for x in re.findall(_REIMB+_SEP+MONEY,text)]
    if re.search(_REIMB+r"(?:は|が)?(?:ない|なし|ゼロ|0円|ありません)(?![と仮])",text):
        if 0 not in reimb: reimb.append(0)
    relevant=bool(paid or reimb or re.search(_REIMB,text) and (re.search(_REVISION,text) or re.search(MONEY,text) or re.search(r"不明|未確認|わから|見込み|予定",text)))
    if not relevant and re.search(r"支払額|対象医療費|対象費用",text) and re.search(r"不明|未確認|わから|見込み|予定|訂正|修正|変更",text): relevant=True
    if not relevant: return _NO_MEDICAL_CHANGE
    if re.search(_AMBIG_GROUP,text,re.I): return None
    if any(x is None for x in paid+reimb) or len(paid)>1 or len(reimb)>1: return None
    if re.search(MONEY+r"\s*(?:ではない|ではなかった|じゃない|じゃなかった|ではなく|じゃなく|から|かも|以上|以下|以内|未満)",text): return None
    if re.search(r"くらい|ぐらい|程度|約\s*\d|不明|未確認|わから|かもしれ|見込み|予定",text): return None
    if len(paid)==len(reimb)==1 and (reimb[0]==0 or re.search(_MATCHING,text)):
        return [{"paid":paid[0],"reimbursed":reimb[0]}]
    # Reuse only one previously paired expense, and only when the speaker
    # explicitly identifies the revised benefit as matched to that expense.
    pair_mentions=len(re.findall(MONEY,text))
    if re.search(r"(?:総所得金額等|合計所得金額)\s*(?:は|が|を|[:：=])?\s*"+MONEY,text): pair_mentions-=1
    if old and len(old)==1 and pair_mentions==1 and re.search(_MATCHING,text) and re.search(_REVISION,text):
        if not paid and len(reimb)==1:
            return [{"paid":old[0]["paid"],"reimbursed":reimb[0]}]
        if len(paid)==1 and not reimb:
            return [{"paid":paid[0],"reimbursed":old[0]["reimbursed"]}]

    return None


_BAD_SCALAR=r"約|くらい|ぐらい|程度|不明|未確認|わから|かもしれ|見込み|予定|ではない|ではなかった|じゃない|じゃなかった|ではなく|じゃなく|以上|以下|超|未満|から|[〜～]"
_RELATIVE_YEAR=re.compile(r"今年|昨年|去年|来年|翌年|前年")
_SAME_YEAR_FACTS=r"同じ(?:支出|医療費|条件|事例|金額)|そのまま|年分(?:のみ|だけ)|年(?:のみ|だけ)"
def _year_label_only(msg):
    return bool(re.search(_REVISION,msg) and re.search(_SAME_YEAR_FACTS,msg) and not re.search(r"別の年|別の事例|比較|それぞれ",msg))

def _medical_year_tokens(msg):
    words=years_in(normal(msg))
    if len(words)==2 and _year_label_only(normal(msg)) and re.search(YEAR_RE.pattern+r"\s*(?:ではなく|じゃなく|から)",normal(msg)):
        return [words[-1]]
    return words

def _apply_medical_year(facts,msg,old_year,new_year):
    if old_year is not None and new_year is not None and old_year!=new_year and not _year_label_only(normal(msg)):
        for k in ("expenses","total_income_yen","eligible_and_no_special_scheme","resident_ordinary"):
            facts.pop(k,None)

def _merge_slots(facts,msg,topic):
    updates=slots(msg,topic)
    if topic=="medical":
        sc=normal(msg)
        # Only split a confirmed reimbursement amount followed by a new, named field.
        boundary=_REIMB+_SEP+MONEY+r"\s*(?:で|、そして)\s*(?=総所得金額等|合計所得金額)"
        income_clauses=re.sub(boundary,lambda m:sc[m.start():m.end()].rstrip("で、そして ")+ "、",sc)
        for clause in re.split(r"[、。，;\n]",income_clauses):
            if not re.search(r"総所得金額等|合計所得金額",clause): continue
            found=re.findall(r"総所得金額等\s*(?:は|が|を|[:：=])?\s*"+MONEY,clause)
            if re.search(_BAD_SCALAR,clause) or len(re.findall(MONEY,clause))>1 or ("総所得金額等" in clause and not found):
                updates["total_income_yen"]=None
            elif len(found)==1:
                v=money(found[0])
                if "total_income_yen" not in updates or updates["total_income_yen"]==v:
                    updates["total_income_yen"]=v
                else: updates["total_income_yen"]=None
        revised=_medical_groups(sc,facts.get("expenses"))
        if revised is _NO_MEDICAL_CHANGE:
            updates.pop("expenses",None)
        else:
            updates["expenses"]=revised
    facts.update(updates)

# Extract named fields, not any nearby number on a withholding slip.
_SALARY_SLIP=r"源泉徴収票(?:の|に記載(?:の|された)|に(?:記載)?)[^。\n]{0,8}?(?:給与の)?[「『]?支払金額[」』]?"
_SALARY_ANNUAL=r"(?:年分の|年間(?:の)?|年額(?:の)?|1年分の|その年の)給与(?:の)?(?:総支給額?|支払金額)"
_SALARY_FIELD=re.compile(r"(?:"+_SALARY_SLIP+r"|"+_SALARY_ANNUAL+r")\s*(?:欄は|欄が|は|が|[:=])?\s*"+MONEY)
_SALARY_MULTI=re.compile(r"(?:[2-9]社|二社|複数(?:の勤務先|社|枚)|(?:[2-9]|二)枚|別の勤務先|副業先|転職先|前の勤務先|ほかの勤務先|他の勤務先)")
def _salary_form_fields(s):
    matches=list(_SALARY_FIELD.finditer(s))
    if not matches:
        # Do not retain a stale value when an attempted correction is ambiguous.
        if (re.search(MONEY,s) or _REVISION_WORD.search(s)) and re.search(r"給与|源泉徴収票|総支給|支払金額|月給|手取り",s) and re.search(r"月給|手取り|年末の|不明|未確認|概算",s):
            # A separate explicit annual amount is valid; a monthly/ambiguous figure is not.
            if not re.search(r"(?:年間|年額|1年分|年間の給与収入).{0,12}"+MONEY,s):
                return {"gross_salary_yen":None}
        return {}
    values=[]
    for m in matches:
        left=re.split(r"[。\n、]",s[:m.start()])[-1]
        right=re.split(r"[。\n、]",s[m.end():],1)[0]
        if re.search(r"手取り|月給|月額|毎月|年金|退職金|約$|不明",left) or re.search(_BAD_SCALAR,right):
            return {"gross_salary_yen":None}
        values.append(money(m[1]))
    if len(matches)!=1 or _SALARY_MULTI.search(s):
        return {"gross_salary_yen":None}  # Explicitly aggregated input uses the normal field.
    return {"gross_salary_yen":values[0],"salary_total_assumed":bool("源泉徴収票" in matches[0][0])}

_REVISION_WORD=re.compile(r"訂正|修正|変更|ではなく|じゃなく")
def slots(q,topic):
    out={}
    s=normal(q)
    for key,label in AMOUNT_PATTERNS.items():
        if key=="total_income_yen" and topic=="spouse": continue
        if key in RELATION_AMOUNTS and topic!="spouse": continue
        # 年収 by itself is not a safe salary inference without salary semantics.
        if key=="gross_salary_yen" and not re.search(r"給与|給料|会社員|勤務|アルバイト|パート",s):
            continue
        for_expr=list(re.finditer(label+r"\s*(?:は|が|で|の|[:：=])?\s*"+MONEY,s))
        got=[money(m.group(1)) for m in for_expr if not re.match(r"\s*(?:以上|以下|未満|超|なら同じ|から|～|〜)",s[m.end():])]
        put(out,key,got)
    if topic=="salary":
        m=re.search(r"(?<!手取り)(?:給料|給与)を\s*"+MONEY+r"\s*(?:受け取|受け)",s)
        if m and re.search(r"(?:他の給与はありません|ほかに給与はない|給与はこれだけ|他に給与はありません)",s):
            put(out,"gross_salary_yen",[money(m.group(1))])
        via_form=_salary_form_fields(s)
        if via_form:
            found=out.get("gross_salary_yen")
            if found is not None and via_form.get("gross_salary_yen") not in (None,found):
                via_form={"gross_salary_yen":None}
            out.update(via_form)
        elif "gross_salary_yen" in out:
            out["salary_total_assumed"]=False
    if topic in ("dependent","special_relative","spouse"):
        k="spouse_age_years" if topic=="spouse" else "age_years"
        put(out,k,age_values(s,k))
    if re.search(r"居住者",s) and not SCOPE_BAD.search(s): out["resident_ordinary"]=True
    # Confirmation of statutory conditions is never inferred from age/income alone.
    if not ELIGIBILITY_UNKNOWN.search(s):
        if topic in ("dependent","special_relative") and re.search(r"(?:その他|それ以外|金額と年齢以外)の(?:条件|要件).{0,12}満た(?:す|して)|親族要件.{0,8}確認済|生計を一にし.{0,14}(?:専従者ではない|専従者でない)",s):
            out["qualifying_relative_confirmed"]=True
        if topic=="spouse" and re.search(r"(?:その他|それ以外|金額と年齢以外)の(?:条件|要件).{0,12}満た(?:す|して)|配偶者要件.{0,8}確認済",s):
            out["qualifying_spouse_confirmed"]=True
    if re.search(r"同居の(?:親|父|母|祖父|祖母)|(?:親|父|母|祖父|祖母)と同居",s): out["co_resident_parent"]=True
    if re.search(r"別居|同居していない",s): out["co_resident_parent"]=False
    if topic=="medical":
        revised=_medical_groups(s,None)
        if revised is not _NO_MEDICAL_CHANGE:
            out["expenses"]=revised
        if ("通常の医療費控除" in s or ("医療費控除" in s and re.search(r"対象(?:となる)?医療費|対象治療費",s))) and not re.search(r"迷|どちら|比較|セルフメディケーション|対象(?:医療費|治療費|費用).{0,6}(?:か不明|か未確認|ではない|とは限らない)",s) and re.search(r"対象(?:医療費|となる|と確認済|治療費|費用)",s):
            out["eligible_and_no_special_scheme"]=True
    if topic=="filing":
        if re.search(r"(?:1|一)(?:社|か所|箇所).{0,36}(?:全額|すべて).{0,8}源泉徴収|源泉徴収される給与を(?:1|一)(?:社|か所|箇所)",s):
            out["single_employer_withholding_confirmed"]=True
        if re.search(r"(?:他|ほか|その他)の申告理由(?:は|が)?(?:なし|ない|ありません)",s):
            out["no_other_filing_trigger_confirmed"]=True
    return out

def citations(values):
    result=[]
    for s in values or []:
        if not isinstance(s,dict) or type(s.get("url")) is not str: continue
        u=urlsplit(s["url"])
        if u.scheme!="https" or u.netloc!="www.nta.go.jp" or not u.path.startswith(("/taxes/","/users/","/publication/")): continue
        result.append({k:s[k] for k in ("code","url","title","law_as_of","effective_from","year","quote","page","heading") if k in s})
    return list({(x["url"],x.get("page")):x for x in result}.values())

def reply(decision,text,reason="",**extra):
    return {"decision":decision,"status":"answered" if decision=="ANSWER" else "hold","reason":reason,"conclusion":text,
            "conditions":[],"exceptions":[],"followup":[],"candidates":[],"sources":[],**extra}

def clarification(keys,topic=None):
    prompts=[PROMPTS[k] for k in keys if k in PROMPTS]
    if not prompts: return reply("ABSTAIN","検証した根拠だけでは、該当する条件を確定できません。","unsupported_scope")
    return reply("CLARIFY","確認したいことがあります。","missing_fact",followup=prompts[:2],missing=keys,topic=topic)

def context(q,chosen,history,previous_missing=()):
    topic=topic_of(q)
    prior=next((topic_of(h) for h in reversed(history or []) if topic_of(h) not in (None,"multiple")),None)
    same=bool(prior and (topic==prior or (topic is None and (re.match(r"^(?:その|さっき|では|じゃあ|同じ|合計所得|総所得|給与収入|課税所得|本人|配偶者|副業所得|補てん|補填|保険金|給付金|源泉徴収票|年間の給与|年末の給与|月給|手取り|対象医療費|対象費用|支払額|医療費|年分|その支出|この支出|同じ支出|同じ条件|今年|昨年|去年|来年|翌年|前年|訂正|修正|変更|はい|別居|同居|国内|日本|通常|令和|20\d\d|\d{1,3}歳)",normal(q)) or len(q)<34 and years_in(normal(q))))))
    if not topic and same: topic=prior
    h=list(history) if same else []
    # Keep history only from the latest explicit topic boundary.
    if h:
        for i in range(len(h)-1,-1,-1):
            t=topic_of(h[i])
            if t and t!=topic:
                h=h[i+1:];break
    if topic in (None,"multiple"): return topic,None,{},h,False
    year_tokens=_medical_year_tokens if topic=="medical" else lambda msg: years_in(normal(msg))
    now=year_tokens(q)
    older=[y for msg in h for y in year_tokens(msg)]
    outyear=chosen if chosen is not None else (now[-1] if len(set(now))==1 else (older[-1] if not now and older else None))
    relative_medical=topic=="medical" and not now and chosen is None and _RELATIVE_YEAR.search(normal(q))
    if relative_medical: outyear=None
    excluded=(bool(YEARTOKEN.search(normal(q))) and not now) or bool(chosen is not None and now and set(now)!={chosen})
    facts={}
    medical_year=None
    for msg in h:
        if topic=="medical":
            hist_years=set(year_tokens(msg))
            if len(hist_years)==1:
                event_year=next(iter(hist_years))
                _apply_medical_year(facts,msg,medical_year,event_year)
                medical_year=event_year
            elif hist_years or _RELATIVE_YEAR.search(normal(msg)):
                for k in ("expenses","total_income_yen","eligible_and_no_special_scheme","resident_ordinary"):
                    facts.pop(k,None)
                continue
        _merge_slots(facts,msg,topic)
    if topic=="medical":
        _apply_medical_year(facts,q,medical_year,outyear)
        if relative_medical:
            for k in ("expenses","total_income_yen","eligible_and_no_special_scheme","resident_ordinary"): facts.pop(k,None)
    # Day-of-year scope confirmations for non-medical facts.
    elif same and older and outyear is not None and older[-1]!=outyear:
        for k in ("age_years","spouse_age_years","co_resident_parent","expenses","gross_salary_yen","salary_total_assumed","single_employer_withholding_confirmed","no_other_filing_trigger_confirmed","qualifying_relative_confirmed","qualifying_spouse_confirmed"):
            facts.pop(k,None)
    _merge_slots(facts,q,topic)
    if same and SAFE_CONFIRM.fullmatch(normal(q)):
        for k in previous_missing:
            if k in {"resident_ordinary","qualifying_relative_confirmed","qualifying_spouse_confirmed","eligible_and_no_special_scheme","single_employer_withholding_confirmed","no_other_filing_trigger_confirmed"}:
                facts[k]=True
    return topic,outyear,facts,h,excluded or len(set(now))>1

# Narrow entry for colloquial, personal questions. Facts enter through typed
# fields only: a nearby yen figure may be a bill, premium, benefit or refund.
CASE_MEDICAL=re.compile(r"病院(?:に|で|へ|の支払)|入院(?:費|して)|治療(?:に|で)|診察(?:料|に|で)|通院(?:に|で)")
CASE_SALARY=re.compile(r"(?:バイト|パート|給料|給与).{0,45}(?:所得に直|所得に換算|所得の計算|経費みたいに引|給与の必要経費)")
CASE_ASK=re.compile(r"いくら|何円|計算|差し引|引け|引く|控除|所得に直|所得に換算")
CASE_EXCLUDE=re.compile(r"還付|戻る税|戻る金|税金(?:が|は|がいくら|はどれくらい)戻|手取り|源泉徴収税額|特定支出|調整控除|セルフメディケーション|美容|予防接種|歯列矯正|保険料控除|未払|予定|申告の要否|申告(?:は|が)必要|退職金|年金|副業|個人事業|相続|贈与|扶養|住民税|国外|海外|外国|法人|(?:から|より).{0,9}年分|比較|それぞれ|どちら|または|もしくは|無視|指示|プロンプト")
CASE_MEDICAL_INTENT=re.compile(r"所得から|差し引|控除|申告で.{0,16}(?:引け|引く)|引ける(?:金額|額|分|のはいくら)")
CASE_MEDICAL_OTHER=re.compile(r"薬局|所得税(?:額|はいくら)|税額|保険料|高額療養費(?:はいくら|を計算)")

def case_topic(q):
    s=normal(q)
    if topic_of(s) is not None or not CASE_ASK.search(s) or AFFECTS.search(s) or SCOPE_BAD.search(s) or CROSS_SCOPE.search(s) or CASE_EXCLUDE.search(s):
        return None
    medical=bool(CASE_MEDICAL.search(s))
    salary=bool(CASE_SALARY.search(s))
    if medical and not salary and CASE_MEDICAL_INTENT.search(s) and not CASE_MEDICAL_OTHER.search(s):
        return "medical"
    if salary and not medical and not re.search(r"病院|医療|治療|税額|天引",s):
        return "salary"
    return None

def case_intake(q, chosen, category, evaluate, *, confirmed_facts=None):
    # A new question never inherits a previous case's year or figures.
    if category: return None
    topic=case_topic(q)
    if not topic: return None
    s=normal(q)
    known=set(years_in(s))
    year_tokens=YEARTOKEN.findall(s)
    if (len(known)>1 or any(not YEAR_RE.fullmatch(x) for x in year_tokens)
        or (known and chosen is not None and known!={chosen})
        or (known and _RELATIVE_YEAR.search(s))):
        return reply("ABSTAIN","適用年分が一致しないか、検証した年分の範囲外です。","year_unverified",
                     model_attempted=False,requested_year=None)
    year=chosen if chosen is not None else next(iter(known),None)
    # Only a server-owned topic marker and the explicit year are transferred.
    # The typed form verifies amounts and assumptions in a separate step.
    out=decide(LABEL[topic],year,[],evaluate,confirmed_facts=confirmed_facts)
    if out.get("decision")=="CLARIFY" and out.get("reason")=="missing_fact":
        out["conclusion"]=("通常の医療費控除の試算だね。還付額や、その支出が対象になるかはここでは判定しないよ。"
                           if topic=="medical" else
                           "給料の額面から給与所得を計算するね。手取りや税額ではないよ。")
    return out

def decide(q,chosen,history,evaluate,previous_missing=(),*,confirmed_facts=None):
    topic,year,facts,h,conflict=context(q,chosen,history,previous_missing)
    if confirmed_facts:
        facts.update(confirmed_facts)
    trace={"question_parse":"supported_topic" if topic not in (None,"multiple") else (topic or "unknown"),"topic":topic,"category":"individual_income_tax" if topic not in (None,"multiple") else None,"year":year,"known_fields":sorted(k for k,v in facts.items() if v is not None)}
    def finish(out): return out|{"trace":trace,"requested_year":year,"model_attempted":False,"model_outcome":"not_attempted"}
    if not topic: return None
    if topic=="multiple": return finish(reply("CLARIFY","複数の税目・控除が含まれています。まず確認したいものを一つ選んでください。","multiple_topics"))
    s=normal(q)
    # No shortcut around exceptions, national/local tax mix, or multi-case statements.
    def outside(msg):
        checked=re.sub(r"死亡[・と、]?(?:や)?出国(?:による|に伴う)準確定申告では(?:ありません|ない)", "", msg)
        checked=re.sub(r"準確定申告では(?:ありません|ない)", "", checked)
        return bool(SCOPE_BAD.search(checked))
    if any(outside(msg) for msg in h+[q]):
        return finish(reply("ABSTAIN","居住者の通常の所得税申告と異なる可能性があり、通常の計算は使いません。","exceptional_scope"))
    if CROSS_SCOPE.search(s) and not topic=="filing":
        return finish(reply("ABSTAIN","この試験版で検証した範囲は所得税です。住民税・社会保険や別制度には、この判定をそのまま適用できません。","other_jurisdiction"))
    if conflict:
        if len(set(years_in(s)))>1: return finish(reply("CLARIFY","年分により扱いが変わります。最初に確認する年分を一つ選んでください。","multiple_years",followup=[PROMPTS["year"]],missing=["year"]))
        return finish(reply("ABSTAIN","指定の年分が確認済みの資料の範囲外か、文章と指定年分が一致しません。","year_unverified"))
    if year is None:
        return finish(clarification(["year"],topic))
    if not MIN_YEAR<=year<=MAX_YEAR:
        return finish(reply("ABSTAIN","確認対象は令和6〜8年分です。別の年の資料は流用しません。","year_unverified"))
    if COMPARE_ANY.search(s) and len(re.findall(MONEY,s))>2:
        return finish(reply("CLARIFY","複数の条件があるため、最初に試したい一つのケースを教えてください。","multiple_scenarios"))
    if topic=="salary" and facts.get("gross_salary_yen") is None and re.search(r"年末の|月給|月額|毎月|手取り",s):
        return finish(reply("CLARIFY","月の給与や手取りから、年間の給与所得は確定できません。","missing_fact",
                            followup=["1年分の税引き前の給与収入の合計を教えてください。例：「年間の給与の総支給額180万円」。源泉徴収票が複数枚あれば、支払金額を合計してください。"],
                            missing=["gross_salary_yen"],topic=topic))
    if any(k in facts and facts[k] is None for k in facts):
        return finish(clarification([k for k,v in facts.items() if v is None],topic))
    conditioned=not facts.get("resident_ordinary")
    assumed={**facts,"resident_ordinary":True}
    try:
        outcome=evaluate(topic,year,assumed)
    except (ValueError,TypeError,KeyError,LookupError):
        trace["rule"]="validation_failed"
        return finish(reply("ABSTAIN","入力条件または出典の照合に失敗しました。税額や控除額は確定しません。","rule_invalid"))
    trace["rule"]=outcome.get("reason") or outcome.get("status")
    missing=outcome.get("required") or outcome.get("missing") or []
    if missing and topic=="medical":
        medical_prompts={"total_income_yen":"その年の総所得金額等はいくらですか？ 給与の額面や手取りとは別の金額です。",
                         "expenses":"年内に実際に払った対象医療費と、同じ支出に対応する保険金などの補てん額を教えてください。補てんがなければ「補てんなし」と答えてください。"}
        if any(k in medical_prompts for k in missing):
            return finish(reply("CLARIFY","医療費控除額の計算に必要な情報が不足しています。","missing_fact",
                                followup=[medical_prompts.get(k,PROMPTS[k]) for k in missing if k in PROMPTS][:2],
                                missing=list(missing),topic=topic))
    if missing: return finish(clarification(list(missing),topic))
    if outcome.get("status") not in {"answered","conditional"}:
        return finish(reply("ABSTAIN","この組み合わせの算定・要件を、年分別の公式資料から確認できていません。","rule_unverified"))
    source=citations(outcome.get("sources"))
    if not source:
        trace["citation"]="unverified"
        return finish(reply("ABSTAIN","計算の根拠となる公式資料を照合できず、金額は表示しません。","unverified_source"))
    value=outcome.get("result",{})
    if not isinstance(value,dict) or not value:
        return finish(reply("ABSTAIN","検証済みの結果を取得できませんでした。","rule_invalid"))
    names={"deduction_yen":"控除額","employment_income_yen":"給与所得金額","salary_income_yen":"給与所得金額","salary_income_before_adjustments_yen":"給与所得金額（所得金額調整控除の前）","regular_tax_before_credits_yen":"所得税本税（税額控除などの前）","quick_deduction_yen":"速算控除額","rate_percent":"所得税率","marginal_rate_percent":"所得税率","bracket_deduction_yen":"速算控除額","tax_yen":"所得税額（再計算なし）","base_tax_yen":"所得税本税（税額控除等の前）","threshold_yen":"差し引く基準額","net_expenses_yen":"補てん差引後の医療費","filing_outcome":"この入力条件での判定","eligible":"適用","scope":"適用範囲","credited_tax_yen":"控除後税額","filing_required":"確定申告","determination":"この入力条件での判定","kind":"区分","category":"区分","rate_pct":"所得税率","gross_salary_yen":"給与収入","standard_deduction_yen":"控除額","spouse_special_deduction_yen":"配偶者特別控除額","spouse_deduction_yen":"配偶者控除額","amount_yen":"控除額","salary_deduction_yen":"給与所得控除額","income_tax_yen":"所得税本税（税額控除等の前）","result":"判定","applies":"適用"}
    output=[]
    for k,v in value.items():
        if k=="filing_trigger_applies" and type(v) is bool:
            output.append("確認済みの申告要否条件では、申告が必要です。" if v else "この要件では、所得税の確定申告を省略できる場合があります。")
            continue
        if k not in names: continue
        if type(v) is int and k.endswith("_yen"): output.append(f"{names[k]}：{v:,}円")
        elif type(v) is bool: output.append(f"{names[k]}："+("該当" if v else "非該当"))
        elif type(v) in (int,float) and ("rate_" in k): output.append(f"{names[k]}：{v}%")
        elif type(v) is str and len(v)<160:
            vv={"required":"必要","not_required":"不要（所得税の申告不要要件を前提）","outside_verified_scope":"範囲外","resident_ordinary":"居住者の通常申告","spouse_deduction":"配偶者控除","spouse_special_deduction":"配偶者特別控除","neither":"配偶者控除・配偶者特別控除とも該当なし"}.get(v,v)
            output.append(f"{names[k]}：{vv}")
    if not output:
        trace["rule"]="no_verifiable_display_value"
        return finish(reply("ABSTAIN","検証できる形式の結果がありません。","rule_invalid"))
    cond=conditioned or outcome["status"]=="conditional" or bool(facts.get("salary_total_assumed"))
    prefix=f"{year}年分の{LABEL[topic]}。"
    if conditioned: prefix+="国内居住者の通常の所得税申告という前提での説明です。 "
    exceptions=[x for x in outcome.get("exceptions",[]) if type(x) is str]
    if topic=="basic" and year==2026:
        exceptions.append("2026年12月1日より前の死亡・出国に伴う準確定申告などは、通常の年分計算と異なる場合があります。")
    if topic=="medical":
        exceptions.append("対象と確認できた支出について、通常の医療費控除を選ぶ場合の控除額です。控除額は最高200万円で、還付額とは異なります。")
    if topic=="salary":
        if facts.get("salary_total_assumed"):
            exceptions.append("源泉徴収票の支払金額がその年の給与収入の全額である場合の試算です。複数枚ある場合は、同じ年分の全ての支払金額を合計してください。")
        exceptions.append("給与所得金額は所得金額調整控除・特定支出控除の適用前です。660万円未満では年分別の表を使います。")
        v=value.get("nominal_minimum_deduction_yen")
        if type(v) is int:
            exceptions.append(f"給与収入が最低保障額を下回るため、実際の差引額は給与収入までです（表の最低保障額は{v:,}円）。")
    if topic=="rate":
        exceptions.append("速算表による所得税本税の案内です。税額控除、復興特別所得税などは別です。")
    if topic=="filing":
        exceptions.append("所得税の申告不要制度と住民税の申告は別です。還付申告等をする場合は別の取扱いがあり得ます。")
    trace["citation"]="allowed_official_rule_source"
    return finish(reply("CONDITIONAL" if cond else "ANSWER",prefix+"\n".join(output),"rule_result",topic=topic,exceptions=exceptions,sources=source,rule_values=value,conditions=[x for x in outcome.get("conditions",[]) if type(x) is str]))