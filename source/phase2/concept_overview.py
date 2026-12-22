"""Exact-source concept explanations, independent of personal calculation."""
import re
from retrieval import source_sections, tax_categories
from . import dialog

BASE="https://www.nta.go.jp/taxes/shiraberu/taxanswer/"
# Source snippets contain no amount tables or year-specific thresholds.
ARTICLES={
 "損益通算": ("shotoku","2250","損益通算とは、各種所得金額の計算上生じた損失のうち一定のもの（損益通算の対象となる所得の範囲（1）から（4）記載の所得）についてのみ、一定の順序にしたがって、総所得金額、退職所得金額または山林所得金額等を計算する際に他の各種所得の金額から控除することです。","損益通算は、一定の所得の損失を他の所得の金額から差し引く仕組みです。すべての赤字が対象になるわけではありません。"),
 '個人事業の赤字': ('shotoku', '2070', '事業所得などに損失（赤字）の金額がある場合で、損益通算の規定を適用してもなお控除しきれない部分の金額（純損失の金額）が生じたときには、その損失額を翌年以後3年間にわたって繰り越して、各年分の所得金額から控除します。', '青色申告では、事業所得などの赤字をその年の損益通算で引ききれないとき、残った純損失を翌年以後の所得から差し引ける制度があります。'),
 '上場株式の売却損': ('shotoku', '1474', 'また、損益通算してもなお控除しきれない損失の金額については、その年分の翌年以後3年間にわたり、確定申告により、上場株式等に係る譲渡所得等の金額および上場株式等に係る配当所得等の金額から繰越控除することができます。', '対象となる上場株式等の売却損は、損益通算しても残った分を、要件を満たして確定申告することで翌年以後の対象所得から差し引ける制度があります。'),
 '自宅の売却損': ('joto', '3203', 'なお、長期譲渡所得に該当する場合で居住用財産を譲渡したときに生じた譲渡損失の金額については、一定の要件を満たす場合に限り、譲渡をした年に事業所得や給与所得など他の所得との損益通算をすることができ、これらの通算を行ってもなお控除しきれない損失の金額については、その譲渡の年の翌年以後3年間にわたり繰り越して控除することができます。', '自宅の売却損は、長期譲渡所得にあたり一定の要件を満たす場合に限り、その年の他の所得と相殺し、残った分を翌年以後に繰り越せる特例があります。'),
 "医療費控除": ("shotoku","1120","自己または自己と生計を一にする配偶者やその他の親族のために医療費を支払った場合","自分や、生計を一にする配偶者・親族のために、その年に実際に支払った医療費が一定額を超えるときに受けられる所得控除です。"),
 "基礎控除": ("shotoku","1199","総所得金額などから差し引くことができる控除の1つに基礎控除があります。","確定申告や年末調整で所得税を計算するときに、総所得金額などから差し引く所得控除の一つです。"),
 "給与所得控除": ("shotoku","1410","給与所得の金額は、給与等の収入金額から給与所得控除額を差し引いて算出します","給与の収入から給与所得を計算するときに差し引く金額です。控除額は給与収入に応じて決まります。"),
 "扶養控除": ("shotoku","1180","納税者に所得税法上の控除対象扶養親族となる人がいる場合には、一定の金額の所得控除が受けられます。","所得税法上の控除対象扶養親族がいる場合に受けられる所得控除です。"),
 "配偶者控除": ("shotoku","1191","所得税法上の控除対象配偶者がいる場合には、一定の金額の所得控除が受けられます。","所得税法上の控除対象配偶者がいる場合に受けられる所得控除です。"),
 "社会保険料控除": ("shotoku","1130","負担すべき社会保険料を支払った場合には、その支払った金額について所得控除を受けることができます。","自分や、生計を一にする配偶者・親族のために対象の社会保険料を支払ったときに受けられる所得控除です。"),
 "生命保険料控除": ("shotoku","1140","生命保険料、介護医療保険料および個人年金保険料を支払った場合には、一定の金額の所得控除を受けることができます。","対象となる生命保険料、介護医療保険料、個人年金保険料を支払った場合に、一定額を所得から差し引ける控除です。"),
 "寄附金控除": ("shotoku","1150","「特定寄附金」を支出した場合には、所得控除を受けることができます。","国や地方公共団体などへの対象となる寄附について受けられる所得控除です。一部は税額控除を選べる場合もあります。"),
 "住宅ローン控除": ("shotoku","1211-1","居住の用に供した年分以後の各年分の所得税額から控除","住宅ローンなどを利用して自宅を取得・増改築し、要件を満たした場合に受けられる税額控除です。所得ではなく、計算した所得税額から引きます。"),
 "贈与税": ("zoyo","4402","贈与税は、個人から贈与により財産を取得したときにかかる税金です。","個人から贈与で財産を受け取ったときにかかる税金です。課税方法や例外は、国税庁のページで確認できます。"),
 "山林所得": ("shotoku","1480","山林所得とは、山林を伐採して譲渡したり、立木のままで譲渡することによって生ずる所得をいいます。ただし、山林を取得してから5年以内に譲渡した場合は、山林所得ではなく事業所得か雑所得になります。また、山林を土地付で譲渡する場合の土地の部分は、譲渡所得になります。","山林を伐採して木を売ったり、立木のまま売ったりして得る所得のことです。取得してから5年以内に売った場合は、山林所得ではなく事業所得か雑所得になります。土地ごと売った場合、土地の部分は別に譲渡所得として扱います。"),
 "地震保険料控除": ("shotoku","1145","特定の損害保険契約等に係る地震等損害部分の保険料または掛金を支払った場合","対象となる地震保険料や掛金を支払った場合に受けられる所得控除です。"),
 "バリアフリー改修の控除": ("shotoku","1220","この控除は、住宅ローン等の利用がなくても適用できます。","自宅に対象のバリアフリー改修をした場合、要件を満たせば所得税から控除できる制度です。住宅ローンがなくても対象になり得ます。"),
 "住宅耐震改修特別控除": ("shotoku","1222","住宅耐震改修をした場合には、一定の金額をその年分の所得税額から控除","対象となる古い自宅を耐震改修した場合に、要件を満たせば所得税から控除できる制度です。"),
 "確定申告": ("shotoku","2020","所得の金額とそれに対する所得税等の額を計算して確定させる手続です。","1年間に生じた所得と、それに対する所得税などを計算して確定させる手続きです。源泉徴収や予定納税があれば、過不足を精算します。"),
}
ARTICLE_HEADINGS = {'個人事業の赤字': '純損失の繰越しと繰戻し', '上場株式の売却損': '概要', '自宅の売却損': '概要'}
LOSS_OPTIONS = ('個人事業の赤字', '上場株式の売却損', '自宅の売却損')
# Curated wording only. Do not use edit distance or substring matches to choose a tax rule.
ALIASES={
 '個人事業の赤字': ('純損失の繰越し', '純損失の繰越', '個人事業の赤字繰越'),
 '上場株式の売却損': ('上場株式の損失繰越', '上場株式の繰越控除'),
 '自宅の売却損': ('自宅売却の赤字繰越', 'マイホーム売却損の繰越控除'),
 "住宅ローン控除": ("住宅控除","住宅ローン減税","住宅借入金等特別控除","住宅借入金特別控除","住宅ローンの控除","住宅ローンの減税","家のローンの控除","家を買ったときのローンの控除"),
 "医療費控除": ("医療費の控除","医療控除","病院代の控除"),
 "基礎控除": ("所得税の基礎控除",),
 "給与所得控除": ("給与控除","給与の控除"),
 "扶養控除": ("扶養の控除","扶養親族の控除"),
 "配偶者控除": ("配偶者の控除",),
 "社会保険料控除": ("社会保険料の控除","社保控除","社保の控除"),
 "生命保険料控除": ("生命保険控除","生命保険の控除","生保控除"),
 "寄附金控除": ("寄付金控除","寄付の控除","寄附の控除"),
 "贈与税": ("贈与の税金",),
 "確定申告": ("所得税の確定申告",),
 "山林所得": ("山林の所得","立木を売ったときの所得"),
}
INCOME=("利子所得","配当所得","不動産所得","事業所得","給与所得","退職所得","山林所得","譲渡所得","一時所得","雑所得")
NAMES={**{k:k for k in (*ARTICLES,*INCOME)},**{a:k for k,aliases in ALIASES.items() for a in aliases}}
AMBIGUOUS={
 "家の控除":("住宅ローン控除","バリアフリー改修の控除","住宅耐震改修特別控除"),
 "保険控除":("社会保険料控除","生命保険料控除","地震保険料控除"),
 "保険料控除":("社会保険料控除","生命保険料控除","地震保険料控除"),
}
AMBIGUOUS.update(dict.fromkeys(('損益繰越', '損益の繰越', '損益の繰り越し', '損失繰越', '損失の繰越', '損失の繰り越し', '赤字繰越', '赤字の繰越', '赤字の繰り越し', '繰越控除', '繰り越し控除', '損益通算と繰越控除'), LOSS_OPTIONS))
YEAR_START=r"(?:(?:令和|平成|昭和)(?:元|\d{1,2})年分|(?:19|20)\d{2}年分)(?:の|における|について[、,]?)?"
START=r"(?:(?:そもそも|一般的に|まず|ざっくり|簡単に)[、,]*)?"
DEFINITION=r"(?:何(?:ですか)?|なに(?:ですか)?|なんですか|何のこと(?:ですか)?|どんな制度(?:ですか)?|どういう(?:制度|意味)(?:ですか)?)"
REQUEST=r"(?:簡単に|ざっくり)?(?:教えて(?:ください)?|説明して(?:ください)?|知りたい(?:です)?)"
END=rf"(?:とは(?:{DEFINITION})?|(?:って|は|っていうのは){DEFINITION}|(?:について|の概要|の意味|の仕組み|の基本)(?:を|が)?(?:{REQUEST})?|を?{REQUEST})?"
PAT=re.compile(START+r"(?:"+YEAR_START+r")?("+ "|".join(map(re.escape,sorted(NAMES.keys()|AMBIGUOUS.keys(),key=len,reverse=True)))+r")"+END+r"[？?。.!！]*")
def reference(label,pages,category=None):
    heading=ARTICLE_HEADINGS.get(label,"概要")
    if label in ARTICLES:
        family,code,quote,summary=ARTICLES[label]
        page=pages.get(code)
        if not page or page.get("law_as_of")!="2026-04-01" or page.get("url")!=BASE+family+"/"+code+".htm":
            return None
        if sum(h==heading and quote in s for h,s in source_sections(page))!=1:
            return None
    elif label in INCOME:
        code="1300"
        page=pages.get(code)
        if not page or page.get("law_as_of")!="2026-04-01" or page.get("url")!=BASE+"shotoku/1300.htm":
            return None
        sections=[s for h,s in source_sections(page) if h=="概要"]
        if len(sections)!=1:return None
        # Slice at exact, separate headings; never borrow the next income type.
        stop=r"\n(?:"+"|".join(map(re.escape,INCOME))+r")\n"
        start=re.search(r"(?:^|\n)"+re.escape(label)+r"\n",sections[0])
        if start is None:return None
        passage=re.split(stop,sections[0][start.end():],maxsplit=1)[0]
        quote=re.split(r"\n(?:詳細はこちら|詳しくは、こちらを参照してください。)",passage,maxsplit=1)[0].strip()
        if not quote.startswith(label+"とは、") or not 8<=len(quote)<=550 or "。" not in quote.split("\n",1)[0]:
            return None
        summary=quote.replace("をいいます。","のことです。").replace("に係る所得のことです。","にあたる所得です。",1)
    else:
        return None
    if category and category not in tax_categories(page.get("tax_category")):return None
    return summary,{k:page[k] for k in ("code","title","url","law_as_of")}|{"quote":quote,"heading":heading}

def overview(label,year,pages,category=None):
    ref=reference(label,pages,category)
    if ref is None:return None
    summary,src=ref
    warning=() if year is None else ("制度の概要です。選んだ年分の適用条件・金額は、この説明では判定していません。",)
    return {**dialog.reply("ANSWER",summary,"official_overview",sources=[src],exceptions=list(warning)),
            "answer_kind":"overview"}

def concept(q,year,pages,category=None):
    match=PAT.fullmatch(re.sub(r"[ \t]+","",dialog.normal(q)))
    if not match:return None
    if match[1] in AMBIGUOUS:
        options=[label for label in AMBIGUOUS[match[1]] if reference(label,pages,category)]
        if AMBIGUOUS[match[1]] == LOSS_OPTIONS:
            if not options:
                return None
            return dialog.reply("CLARIFY","繰越控除は、何の損失かによって扱いが違うよ。どれに近い？",
                                "ambiguous_concept",overview_options=options,followup=options,
                                additional_overview_options=["損益通算"] if reference("損益通算",pages,category) else [])
        return dialog.reply("CLARIFY","近い候補がある。どの話かな？","ambiguous_concept",
                            overview_options=options,
                            followup=["どの控除のことか、候補の中から選んでね。"])
    result=overview(NAMES[match[1]],year,pages,category)
    if result is None and not category:
        return dialog.reply("ABSTAIN","国税庁の制度説明の根拠を確認できませんでした。","scope_source_missing")
    return result
