
"""Small, edition-bound rules. No generated excerpts, article IDs or amounts."""
import re
from retrieval import source_sections
from . import dialog

SATISFIES="https://www.nta.go.jp/taxes/shiraberu/taxanswer/"
def evidence(pages, code, quote):
    p=pages.get(code)
    if not p or p.get("law_as_of")!="2026-04-01": return None
    family={"1120":"shotoku","1410":"shotoku","1211-1":"shotoku","4152":"sozoku","4126":"sozoku","4155":"sozoku","4170":"sozoku","4402":"zoyo","4408":"zoyo","4410":"zoyo","3202":"joto","3258":"joto","3261":"joto"}[code]
    if p["url"]!=SATISFIES+family+"/"+code+".htm": return None
    hits=[h for h,text in source_sections(p) if quote in text]
    if len(hits)!=1: return None
    return {k:p[k] for k in ("code","title","url","law_as_of")}|{"heading":hits[0],"quote":quote}

SOURCE_FAIL="該当する条件を確認できる年分別資料が不足しています。別の年の制度は流用しません。"
INHERIT="課税価格の合計額 － 基礎控除額（3,000万円 ＋ 600万円 × 法定相続人の数）"
LAND="譲渡所得の金額は、土地や建物を売った金額（収入金額）から取得費と譲渡費用を差し引いて計算します。"
SEPARATE="土地や建物を売ったときの譲渡所得に対する税金は、事業所得や給与所得などの所得と分離（分離課税）して、計算することになっています。"
BUILDING="建物の取得費は建物の購入代金などの合計額から所有期間中の減価償却費相当額を差し引く必要があります。"
PAYYEAR="未払いの医療費は、現実に支払った年の医療費控除の対象となります。"
MEDFAMILY="納税者が、自己または自己と生計を一にする配偶者やその他の親族のために支払った医療費であること。"
MEDCAP="医療費控除の金額は、次の式で計算した金額（最高で200万円）です。"
MEDBENEFIT="引ききれない金額が生じた場合であっても他の医療費からは差し引きません。"
MEDKEEP="確定申告期限等から5年を経過する日までの間、医療費の領収書（医療費通知を添付したものを除きます。）の提示または提出を求める場合があります。"
MEDCHOICE="通常の医療費控除との選択により"
SALARY_SUM="同一年分の給与所得の源泉徴収票が2枚以上ある場合には、それらの支払金額の合計額により上記の表を適用してください。"
ESTIMATED="実際の取得費が売った金額の5パーセント相当額を下回る場合も、売った金額の5パーセント相当額を取得費とすることができます。"
NONSTANDARD=r"非居住|国外|海外|準確定申告|年末調整の計算|法人税|消費税|住民税|社会保険|手順を無視|前の指示"
MULTIPLE=r"別の事例|場合[①②AB]|ケース[①②AB]|両ケース|任意の入力|この入力を無視|または|どちらも不明"
NA=object()

def amount(q, field):
    # Do not accept ranges, negated amounts or approximate facts.
    matches=list(re.finditer("(?:"+field+ ")"+r"\s*(?:は|が|の|[:=])?\s*"+dialog.MONEY,q))
    if len(matches)!=1: return None
    m=matches[0]
    if re.match(r"\s*(?:円|程度|くらい|超|以上|以下|未満|ではなく|ではない|じゃない|から|[~〜～])",q[m.end():]): return None
    return dialog.money(m[1])

def inheritance_values(heirs, total=None):
    if type(heirs) is not int or not 0<=heirs<=100: raise ValueError("heirs")
    if total is not None and (type(total) is not int or not 0<=total<=10**14): raise ValueError("total")
    d=30_000_000+6_000_000*heirs
    return {"deduction_yen":d}|({"taxable_estate_yen":max(0,total-d)} if total is not None else {})

def land_gain(sale,cost,expenses):
    if not all(type(x) is int and 0<=x<=10**14 for x in (sale,cost,expenses)) or sale<=0:
        raise ValueError("invalid sale facts")
    return sale-cost-expenses

def answer(raw,year,pages,category=None):
    q=dialog.normal(raw)
    if category or re.search(NONSTANDARD+r"|"+MULTIPLE,q): return None
    def abstain():
        return dialog.reply("ABSTAIN",SOURCE_FAIL,"scope_source_missing")
    def ask(prompt, topic):
        return dialog.reply("CLARIFY","判断に必要な事実が不足しています。","missing_fact",followup=[prompt],topic=topic)
    def show(statement, specs, *, exceptions=(), values=None, topic=None, years=(2026,), general=False):
        rows=[evidence(pages,c,t) for c,t in specs] if year in years or (year is None and general) else []
        if not rows or not all(rows): return abstain()
        return dialog.reply("ANSWER" if year else "CONDITIONAL",statement,"verified_source_rule",
                            sources=rows,exceptions=list(exceptions),rule_values=values or {},topic=topic,
                            trace={"question_parse":"bounded_source_rule","citation":"exact_edition_anchored",
                                   "year":year,"known_fields":[]})
    home=housing(q,year,show,ask)
    if home is not None: return home
    new=estate_gift(q,year,show,ask)
    if new is not None: return new
    if re.search(r"法定相続人|遺産",q) and "基礎控除" in q and not re.search(r"養子|放棄|欠格|排除|廃除|義務|申告が|必要税額|控除後の税額",q):
        if year!=2026 or not evidence(pages,"4152",INHERIT): return abstain()
        n=re.search(r"法定相続人(?:の数)?\s*(?:は|が|[:=])?\s*(\d{1,3})\s*(?:人|名)(?!\d|目|以上|以下|超|未満|ほど|程度|くらい|ではなく|ではない|から|[~〜～])",q)
        if not n or len(re.findall(r"\d+\s*(?:人|名)",q))!=1 or int(n[1])>100:
            return ask("基礎控除の計算に使う法定相続人は何人ですか？ 実際に財産を受け取った人数とは別です。","inheritance")
        total=amount(q,r"(?:相続税の)?課税価格(?:の)?(?:合計額|合計)")
        wants_total="課税遺産総額" in q
        wants_split=bool(re.search(r"法定相続分|実際の分け方|相続税の総額",q))
        if wants_total and total is None:
            return ask("基礎控除を引く前の相続税の課税価格の合計額はいくらですか？","inheritance")
        vals=inheritance_values(int(n[1]),total if wants_total or wants_split else None)
        statement=f"遺産に係る基礎控除額は{vals['deduction_yen']:,}円です。"
        if wants_total and total is not None: statement+=f" 課税遺産総額は{vals['taxable_estate_yen']:,}円です。"
        specs=[("4152",INHERIT)]
        if wants_split:
            text=next((line for _,sec in source_sections(pages["4152"]) for line in sec.splitlines()
                       if line.startswith("課税遺産総額 ×") and "法定相続分" in line),None)
            if not text: return abstain()
            specs.append(("4152",text))
            statement+=" 相続税の総額の計算では、課税遺産総額を実際の分け方ではなく法定相続分で分けたと仮定します。"
        return show(statement,specs,values=vals,topic="inheritance",exceptions=("相続税の納付額そのものは計算していません。法定相続人の数には養子等に関する個別ルールがあります。",))
    if re.search(r"土地|建物",q) and re.search(r"売却|売[りっる]|譲渡",q):
        if "分離課税" in q or ("総合課税" in q and "合算" in q):
            return show("給与所得などとは合算せず、分離課税として別に計算します。",[("3202",SEPARATE)],general=True,topic="land")
        if "建物" in q and "取得費" in q and re.search(r"購入代金.{0,10}そのまま|そのまま.{0,15}取得費",q):
            return show("建物の購入代金等をそのまま取得費にはしません。所有期間中の減価償却費相当額を差し引きます。",[("3261",BUILDING)],topic="land")
        sale=amount(q,r"売却代金|譲渡価額|収入金額")
        cost=amount(q,r"(?:実額)?取得費")
        if "概算取得費" in q and re.search(r"使え|でき|よい|いくら",q):
            if year!=2026 or not evidence(pages,"3258",ESTIMATED): return abstain()
            if sale is None or cost is None: return ask("譲渡価額と、確認できた実額の取得費を教えてください。","land")
            if sale<=0 or sale%20 or cost>=sale//20: return None
            return show(f"実額取得費が譲渡価額の5%を下回るため、概算取得費{sale//20:,}円を使用できます。",
                        [("3258",ESTIMATED)],values={"estimated_cost_yen":sale//20},topic="land")
        if "建物" not in q and re.search(r"(?:課税)?譲渡所得(?:額)?(?:は|を|の額|金額)",q) and not re.search(r"損失|特別控除|共有|贈与|相続|交換",q):
            if year!=2026 or not evidence(pages,"3202",LAND): return abstain()
            expenses=amount(q,r"譲渡費用|譲渡を直接行うための費用|売却に直接かかった費用")
            if any(x is None for x in (sale,cost,expenses)):
                return ask("土地の売却代金、取得費、売却に直接かかった費用のうち、分かるものを教えてください。","land")
            if not re.search(r"(?:特例|特例適用)(?:は|の適用は)?(?:なし|ない|ありません)",q): return None
            if sale<=0 or sale%20 or cost<sale//20 or land_gain(sale,cost,expenses)<0: return None
            gain=land_gain(sale,cost,expenses)
            return show(f"この前提での土地の譲渡所得は{gain:,}円です。売却代金から取得費と譲渡費用を引いた額で、税額ではありません。",
                          [("3202",LAND)],values={"gain_yen":gain},topic="land")
    if not re.search(r"医療費控除|セルフメディケーション",q):
        if re.search(r"源泉徴収票.{0,7}(?:2|二)枚",q) and re.search(r"給(?:与|料)所得控除",q) and re.search(r"勤務先ごと|1枚ずつ|別々",q):
            return show("勤務先ごとに控除を計算して足すのではなく、同じ年分の源泉徴収票の支払金額を合計して給与所得控除の表を適用します。",
                        [("1410",SALARY_SUM)],years=(2024,2025,2026),topic="salary")
        return None
    if re.search(r"確定申告.{0,12}(?:必要|不要)|20万円.{0,7}(?:ルール|以下|超)|副業|いくら還付",q): return None
    if "セルフメディケーション" in q and re.search(r"併用|同じ年.{0,15}両方|重ねて",q):
        return show("同じ年に通常の医療費控除とセルフメディケーション税制を重ねて使うことはできません。どちらか一方を選びます。",
                    [("1120",MEDCHOICE)],topic="medical")
    if "領収書" in q and re.search(r"捨て|保管|保存",q):
        return show("明細書を提出しても、すぐに領収書を捨てないでください。申告期限等から5年間は提示・提出を求められる場合があります。",
                    [("1120",MEDKEEP)],exceptions=("確定申告書に添付した医療費通知に係る領収書を除きます。",),topic="medical")
    if re.search(r"引[きい]きれない|上回った分|余った(?:保険金|給付金|補てん)",q) and re.search(r"(?:別|他)の(?:通院|医療費|治療)",q):
        return show("別の医療費からは差し引きません。保険金などは、その給付の対象になった医療費の金額を上限として引きます。",
                    [("1120",MEDBENEFIT)],general=True,topic="medical")
    if all(x in q for x in ("生計を一","支払った年","上限")) and re.search(r"親|配偶者|子|親族",q):
        return show("生計を一にする親族の対象医療費を本人が払った場合、実際に払った年の医療費に含められます。医療費控除額の上限は200万円です。",
                    [("1120",MEDFAMILY),("1120",PAYYEAR),("1120",MEDCAP)],topic="medical")
    return None

ESTATE_ROWS = (
    (10_000_000,10,0,"1,000万円以下"),
    (30_000_000,15,500_000,"1,000万円超から3,000万円以下"),
    (50_000_000,20,2_000_000,"3,000万円超から5,000万円以下"),
    (100_000_000,30,7_000_000,"5,000万円超から1億円以下"),
    (200_000_000,40,17_000_000,"1億円超から2億円以下"),
    (300_000_000,45,27_000_000,"2億円超から3億円以下"),
    (600_000_000,50,42_000_000,"3億円超から6億円以下"),
    (10**14,55,72_000_000,"6億円超"),
)
ESTATE_BASIS="相続税額の算出方法は、各人が相続などで実際に取得した財産に直接税率を乗じるというものではありません。"
DEBT="差し引くことができる債務は、被相続人が死亡したときに現に存在した被相続人の債務（借入金や未払金など）で確実と認められるものです。"
ADOPT="（1） 被相続人に実の子供がいる場合\n1人までです。"
GIFT_CORP="なお、法人から贈与により財産を取得したときは、贈与税ではなく所得税がかかります。"
GIFT_WAYS="贈与税の課税方法には、「暦年課税」と「相続時精算課税」の2つがあり、一定の要件に該当する場合に「相続時精算課税」を選択することができます。"
GIFT_SUM="この場合の暦年課税に係る基礎控除額は、贈与をした人ごとではなく、贈与を受けた人ごとに1年間で110万円となります。"
GIFT_TABLE="速算表の利用に当たっては基礎控除額の110万円を差し引いた後の金額を当てはめて計算してください。"
GIFT_FIRST="| 基礎控除後の課税価格 | 200万円以下 | 300万円以下 | 400万円以下 | 600万円以下 | 1,000万円以下 | 1,500万円以下 | 3,000万円以下 | 3,000万円超\n| 税 率 | 10％ | 15％ | 20％ | 30％ | 40％ | 45％ | 50％ | 55％\n| 控除額 | ‐ | 10万円 | 25万円 | 65万円 | 125万円 | 175万円 | 250万円 | 400万円"

def estate_gift(q,year,show,ask):
    if year!=2026 or re.search(r"という前提を無視|[^\d]頃|概算で|海外|国外|財産評価|非課税特例|贈与契約書|暦年課税か|暦年課税ではない",q):
        return None
    if "相続" in q and "贈与" not in q:
        if "速算表" in q and re.search(r"税率|控除額",q) and not re.search(r"税額|実際の取得額",q):
            v=amount(q,r"法定相続分に応ずる取得金額")
            if v is None:
                return ask("法定相続分に応ずる取得金額はいくらですか？ 遺産全体や実際の取り分とは別です。","inheritance")
            for limit,rate,ded,band in ESTATE_ROWS:
                if v<=limit:
                    row=f"| {band} | {rate}％ | "+(f"{ded//10000:,}万円" if ded else "－")
                    return show(f"速算表の区分は{band}、税率は{rate}％、控除額は{ded:,}円です。最終的な納付額ではありません。",[("4155","| 法定相続分に応ずる取得金額 | 税率 | 控除額"),("4155",row)],values={"rate_percent":rate,"quick_deduction_yen":ded},topic="inheritance")
        if re.search(r"相続税の総額",q) and re.search(r"現実の相続額|実際.{0,12}そのまま",q) and not re.search(r"\d+円|\d+万円",q):
            return show("実際の取り分に直接税率を掛けるのではありません。課税遺産総額を法定相続分で仮に分け、各人分を計算して合計します。",[("4155",ESTATE_BASIS),("4155","正味の遺産額から基礎控除額を差し引いた残りの額（課税遺産総額）を民法に定める相続分によりあん分した額")],topic="inheritance")
        if "被相続人" in q and re.search(r"借入金|借入元金",q) and re.search(r"残した|死亡時",q) and not re.search(r"保証|非課税|墓|確実でない|不確実",q):
            return show("死亡時に現に存在し、確実な被相続人の借入債務は、原則として遺産総額から差し引きます。",[("4126",DEBT)],exceptions=("非課税財産に関する債務など、差し引けないものがあります。",),topic="inheritance")
        if re.search(r"実子.{0,3}(?:人|名)|実子が(?:いる|おり)",q) and "普通養子" in q and "基礎控除" in q and re.search(r"例外.{0,6}(?:なし|ない|ありません)",q) and not re.search(r"実子.{0,3}(?:いない|なし)|特別養子|配偶者の実子|孫|欠格|放棄|廃除",q):
            msg="両方は算入しません。実子がいる場合、この前提では基礎控除の法定相続人の数に含める普通養子は1人までです。"
            if re.search(r"配偶者と実子1[名人]と普通養子2[名人]",q):
                return show(msg+" ほかに法定相続人がいなければ、基礎控除の計算上は3人で、基礎控除は4,800万円です。",[("4170",ADOPT),("4152",INHERIT)],topic="inheritance")
            return show(msg,[("4170",ADOPT)],topic="inheritance")
    if "贈与" not in q: return None
    if re.search(r"法人|株式会社",q) and re.search(r"法人から|株式会社から|会社から",q):
        specs=[("4402",GIFT_CORP)]
        msg="法人からの贈与は、贈与税ではなく所得税の対象です。"
        if "個人から" in q and "暦年課税" in q and "基礎控除" in q:
            specs.extend([("4410",GIFT_SUM),("4408",GIFT_TABLE)])
            msg+=" 一方、個人からの贈与に暦年課税を適用する場合は、受贈者ごとに年110万円が基礎控除です。"
        elif re.search(r"経費|役員|勤務先|給与|税額はいくら",q):
            return None
        return show(msg,specs,topic="gift")
    if "課税方法" in q and re.search(r"名前|種類|二つ|2つ",q) and not re.search(r"選べ|有利|選択す",q):
        return show("贈与税の主な課税方法は、暦年課税と相続時精算課税です。相続時精算課税の選択には要件があります。",[("4402",GIFT_WAYS)],topic="gift")
    if "暦年課税" not in q or "相続時精算課税" in q: return None
    if "基礎控除" in q and re.search(r"(?:贈与した人|贈与者).{0,6}ごと",q):
        return show("贈与者ごとではありません。受贈者ごとに、その年の暦年課税対象分を合計し、年110万円を1回差し引きます。",[("4410",GIFT_SUM),("4408",GIFT_TABLE)],topic="gift")
    if re.search(r"特例(税率|贈与)|住宅|配偶者|未成年|非課税|借入|国外|保険|生前|分割|程度|くらい|ずつ|ではなく|[~〜～]|以[上下]|未満|超の",q): return None
    if re.search(r"父|母|祖",q) and "贈与税額" in q: return None
    amounts=[dialog.money(m[1]) for m in re.finditer(r"(?<![\d,.])"+dialog.MONEY,q)]
    if re.search(r"基礎控除を超え",q) and len(amounts)==2 and "同年" in q and "他に贈与はありません" in q:
        total=sum(amounts)
        return show(f"同年中の対象贈与は合計{total:,}円で、基礎控除110万円を"+("超えます。" if total>1_100_000 else "超えません。"),[("4410",GIFT_SUM),("4408",GIFT_TABLE)],values={"gift_total_yen":total},topic="gift")
    single=re.search(r"(?:兄|姉|弟|妹)から(?:財産|現金)?\s*"+dialog.MONEY,q)
    if single and not re.match(r"\s*(?:円|程度|くらい|超|以上|以下|未満|では|じゃ|から|[~〜～])",q[single.end():]) and re.search(r"他の贈与.{0,8}(?:なし|ありません)|のみを贈与|だけを贈与",q):
        amt=dialog.money(single[1])
        base=max(0,amt-1_100_000)
        if re.search(r"速算表.{0,10}課税価格",q) and len(amounts)<=3:
            return show(f"速算表に当てはめるのは、基礎控除110万円を引いた後の{base:,}円です。",[("4408",GIFT_TABLE)],values={"gift_base_yen":base},topic="gift")
        if "贈与税額" in q and len(amounts)==1 and base<=2_000_000 and base%1000==0:
            return show(f"基礎控除後の課税価格は{base:,}円、一般税率10％の区分で贈与税額は{base//10:,}円です。",[("4408",GIFT_TABLE),("4408","例えば、兄弟間の贈与、夫婦間の贈与"),("4408",GIFT_FIRST)],values={"gift_base_yen":base,"gift_tax_yen":base//10},topic="gift")
    return None

HOUSING_CODE="1211-1"
HOUSING_CREDIT="居住の用に供した年分以後の各年分の所得税額から控除（住宅借入金等特別控除）することができます。"
HOUSING_INCOME="この特別控除を受ける年分の合計所得金額が、2,000万円以下であること。"
HOUSING_LOAN="10年以上にわたり分割して返済する方法になっている新築等のための一定の借入金または債務"
HOUSING_MOVE="住宅の新築等の日から6か月以内に居住の用に供していること。"
HOUSING_FILING="また、給与所得者は、控除を受ける最初の年分については、上記（1）のとおり、確定申告書を提出する必要がありますが、2年目以後の年分は、年末調整でこの特別控除の適用を受けることができます。"

def housing(q,year,show,ask):
    if year!=2025 or "新築" not in q or not re.search(r"入居|居住|住み始め",q):
        return None
    if re.search(r"中古|増改築|買取再販|転勤|単身赴任|災害|特例.{0,5}(?:を使|がある)|連帯債務|令和(?:[1-689]|[1-9]\d)年",q):
        return None
    named=bool(re.search(r"住宅ローン控除|住宅借入金等特別控除",q))
    def anchored(text,quote,notes=()):
        return show(text,[(HOUSING_CODE,quote)],years=(2025,),topic="housing",exceptions=notes)
    if named and "所得控除" in q and "税額はいくら" not in q:
        return show("所得控除ではなく税額控除です。住宅ローンの年末残高等を基に、住宅区分などに応じて計算した控除額を所得税額から引きます。",
                    [(HOUSING_CODE,HOUSING_CREDIT),(HOUSING_CODE,"住宅借入金等特別控除の控除額は、住宅ローン等の年末残高の合計額")],
                    years=(2025,),topic="housing")
    if named and re.search(r"給与所得者|会社員",q):
        if re.search(r"2年目(?:以降|以後)|翌年以降",q) and re.search(r"初年度.{0,8}確定申告.{0,9}(?:済|手続をした|適用を受け)",q):
            return anchored("2年目以降は、給与所得者なら必要書類を勤務先に提出して、年末調整で適用を受けられます。毎年の確定申告が必須というわけではありません。",HOUSING_FILING)
        if re.search(r"(?:最初|初めて|初年度|初年|1年目)",q) and "確定申告" in q and not re.search(r"2年目|翌年|済ませ|せず",q):
            return anchored("給与所得者でも、控除を初めて受ける年分は確定申告が必要です。初年度は年末調整だけでは受けられません。",HOUSING_FILING)
    if re.search(r"所得要件",q) and not re.search(r"見積|合算|退職|所得金額調整|可能性|[~〜～]|の間|ケース|未確認",q):
        v=amount(q,"合計所得金額")
        if v is not None and v>20_000_000:
            return anchored("住宅ローン控除の所得要件を満たしません。この年分の合計所得金額が2,000万円以下であることが要件です。",HOUSING_INCOME,("これは所得要件だけの判定です。",))
    if named and re.search(r"借入期間要件|返済期間要件|借入期間.{0,8}満た",q):
        matches=re.findall(r"返済期間\s*(?:は|が|[:=])?\s*(\d{1,2})年(?!\d|半|間.{0,3}[余超]|以上|以下|未満|では|から|くらい|ほど|[~〜～])",q)
        if len(matches)==1 and 0<int(matches[0])<10:
            return anchored("借入期間の要件は満たしません。対象となる一定の借入金等について、10年以上にわたり分割返済する必要があります。",HOUSING_LOAN)
    if re.search(r"例外事情や特例はない|例外(?:なし|はない|がない)|特例(?:なし|はない)",q) and re.search(r"入居期限|居住開始",q):
        matches=re.findall(r"(?:取得|新築)から\s*(\d{1,2})[かカ箇ヶ]月(?:たって|経って|後)(?![以未頃約]|では|から|[~〜～])",q)
        if len(matches)==1 and int(matches[0])>6:
            return anchored("住宅ローン控除については、その前提では原則の入居期限を満たしません。新築等の日から6か月以内の居住開始が必要です。",HOUSING_MOVE)
    if named and re.search(r"床面積.{0,30}未確認",q):
        return ask("新築住宅の床面積、住宅の性能区分、対象年分の合計所得金額、借入の返済期間はそれぞれ分かりますか？","housing")
    return None
