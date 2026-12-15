"""Narrow R7 salary filing rules with a frozen official edition and exact excerpts."""
import re
from . import dialog
from .core_answers import amount
from retrieval import source_sections
URL="https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/2025/pdf/001.pdf"
SHA="9691e822b247dd06925fc05f50b9734f1d2e70bd306ea62804835f7b7c6d2328"
MAIN="給与を1か所から受けていて、かつ、その給与の全部が源泉徴収の対象となる場合において、各種の所得金額（給与所得、退職所得を除く。）の合計額が20万円を超える人"
HIGH="給与の年間収入金額が2,000万円を超える人"
NET="総収入金額 – 必要経費 ＝ 業務に係る雑所得"
MED="医療費の領収書から「医療費控除の明細書」または「セルフメディケーション税制の明細書」を作成（注1）し、確定申告書に添付してください。"
GUIDE4="合計額が20万円を超える"
GUIDE5="給与所得者や公的年金等の雑所得がある方（年金所得者）が還付申告をする場合は、その他の各種の所得も申告が必要です"
def article(pages,code,quote):
    p=pages.get(code)
    if not p or p.get("law_as_of")!="2026-04-01" or p.get("url")!=f"https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/{code}.htm": return None
    sections=[h for h,t in source_sections(p) if quote in t]
    if len(sections)!=1: return None
    return {k:p[k] for k in ("code","title","url","law_as_of")}|{"heading":sections[0],"quote":quote}
def guide(records,page,anchor):
    for r in records:
        if (r.get("id"),r.get("tax_year"),r.get("url"),r.get("sha256"))!=("r7-guide",2025,URL,SHA): continue
        for s in r.get("sections",[]):
            text=s.get("text","")
            match=re.search(r"\s*".join(re.escape(c) for c in anchor),text)
            if s.get("page")==page and match:
                return {"title":r["title"],"url":URL+f"#page={page}","page":page,
                        "tax_year":2025,"source_sha256":SHA,"heading":s["heading"],"quote":match.group(0)}
    return None
def answer(raw,year,pages,records):
    if year!=2025: return None
    q=dialog.normal(raw)
    if re.search(r"非居住|海外|外国|災害|同族会社|年金|退職金|同時に|だけとは限ら|源泉徴収されていない|年末調整済み?(?:ではない|でない)|少なくとも|前後|くらい|概算|未確定|外貨|赤字|相殺|損失|前年|仮定を無視|[①②].{0,100}[①②]",q): return None
    if not ("確定申告" in q or "還付申告" in q): return None
    def show(text,specs,*,pg=4,anchor=GUIDE4,values=None,exceptions=()):
        refs=[article(pages,c,t) for c,t in specs]+[guide(records,pg,anchor)]
        if not all(refs):
            return dialog.reply("ABSTAIN","令和7年分の根拠の一致を確認できませんでした。","scope_source_missing")
        return dialog.reply("ANSWER",text,"verified_source_rule",sources=refs,exceptions=list(exceptions),rule_values=values or {},topic="filing")
    if re.search(r"非課税|あらゆる税",q) and "副業所得" in q and "20万円以下" in q:
        return show("非課税という意味ではありません。20万円の基準は一定の給与所得者の所得税の確定申告の要否に関するものです。住民税の申告の要否は別に確認してください。",[("1900",MAIN)])
    one=bool(re.search(r"給与(?:は|が)?1社|給与1か所|給与収入は1社|給与.{0,6}の給与1社",q))
    if not one or re.search(r"2社|二社|2か所|複数社|ではなく",q): return None
    gross=amount(q,r"年収|給与収入")
    if gross is None:
        g=re.search(r"給与収入は1社の\s*"+dialog.MONEY,q)
        if g and not re.match(r"\s*(?:[~〜～]|程度|前後|以上|以下|ではな)",q[g.end():]):gross=dialog.money(g[1])
    net=amount(q,r"(?:副業|業務の雑)所得|給料と退職所得以外の所得(?:がちょうど)?")
    if gross is None or not 0<gross<=10**10: return None
    if gross>20_000_000 and "源泉徴収済" in q and "他の所得なし" in q and ("必要" in q or "必須" in q):
        return show("給与の年間収入が2,000万円を超えるため、原則として所得税の確定申告が必要です。",[("1900",HIGH)],anchor="給与の収入金額が2,000万円を超える",exceptions=("還付になる場合など、申告義務の最終判断には税額・控除の確認が必要です。",))
    if gross>20_000_000 or not re.search(r"年末調整済(?:み)?",q): return None
    scope=("給与は1か所、全部が源泉徴収の対象で、ほかに申告事由がない通常の場合です。住民税は別に確認してください。",)
    if "還付" in q and "医療費控除" in q and re.search(r"省いて|含め|合わせて",q) and net is not None and 0<net<=200_000:
        return show("20万円以下でも、医療費控除の還付申告をするなら、副業所得も合わせて申告に含めます。",[("1900",MAIN),("1120",MED)],pg=5,anchor=GUIDE5)
    if "還付" in q: return None
    src=[("1900",MAIN)]
    gross_side=amount(q,r"副業の売上")
    costs=amount(q,r"必要経費")
    calc=gross_side is not None and costs is not None and costs<=gross_side and bool(re.search(r"ほかの所得.{0,10}なし|ほかの所得.{0,15}申告事由.{0,4}なし",q))
    if calc:
        # Do not substitute sales for income or offset unrelated losses.
        if net is not None: return None
        net=gross_side-costs
        src.append(("1500",NET))
    if net is None or not re.search(r"必要|必須|不要",q): return None
    if net>200_000 and not (re.search(r"だけ|のみ|ほかの所得.{0,10}なし",q)):return None
    if net<=200_000 and not re.search(r"申告(?:事由|理由).{0,4}(?:ない|なし|ありません)",q):return None
    prefix=f"この副業が業務に係る雑所得なら、売上から必要経費を引いた所得は{net//10_000}万円です。" if calc and net%10_000==0 else f"この副業が業務に係る雑所得なら、売上から必要経費を引いた所得は{net:,}円です。" if calc else ""
    if net>200_000:
        msg="給与・退職所得以外の所得が20万円を超えるので、原則として所得税の確定申告が必要です。"
    else:
        msg="給与・退職所得以外の所得が20万円以下で、ほかの申告事由がなければ、原則として所得税の確定申告は不要です。"
    if calc: scope+=("必要経費として認められない支出がある場合や、別の所得がある場合は再判定が必要です。",)
    return show(prefix+msg,src,values={"other_income_yen":net},exceptions=scope)
