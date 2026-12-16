"""Typed clarifications. Revalidate each step against the rule, never a model."""
import time
from mitsuba_core import engine
from retrieval import norm, source_sections, tax_categories
from . import dialog
from .rules import CODE, evaluate

NUMBERS={
    "total_income_yen":"合計所得金額（円）",
    "gross_salary_yen":"税引き前の年間給与収入の合計（円）",
    "taxable_income_yen":"所得控除を差し引いた後の課税所得（円）",
    "age_years":"対象親族のその年の12月31日時点の年齢（歳）",
    "spouse_age_years":"配偶者のその年の12月31日時点の年齢（歳）",
    "taxpayer_total_income_yen":"本人の合計所得金額（円）",
    "spouse_total_income_yen":"配偶者の合計所得金額（円）",
    "other_income_yen":"給与・退職所得以外の所得の合計（円。副業は売上ではなく所得）",
}
FLAGS={
    "qualifying_relative_confirmed":"対象者と生計を一にし、事業専従者などの除外条件に該当しませんか？",
    "qualifying_spouse_confirmed":"婚姻届を出した配偶者と生計を一にし、事業専従者などの除外条件に該当しませんか？",
    "co_resident_parent":"納税者本人または配偶者の直系尊属で、日常的に同居していますか？",
    "eligible_and_no_special_scheme":"対象となる医療費を集計済みで、通常の医療費控除を選びますか？",
    "single_employer_withholding_confirmed":"給与の支払先は1か所で、給与の全額が源泉徴収の対象ですか？",
    "no_other_filing_trigger_confirmed":"副業以外に申告する理由がないことを確認できましたか？",
    "resident_ordinary":"国内居住者の通常の申告ですか？ 死亡・出国に伴う準確定申告ではありませんか？",
}
MED_QUOTE="医療費控除の金額は、次の式で計算した金額（最高で200万円）です。"
SUPPORTED=set(NUMBERS)|set(FLAGS)|{"year","expenses"}

def fields(out):
    if out.get("decision")!="CLARIFY" or out.get("reason")!="missing_fact" or out.get("topic") not in CODE:
        return []
    keys=out.get("missing") or []
    if not keys or set(keys)-SUPPORTED:return []
    topic=out["topic"]
    # Field IDs and labels are owned by the rule registry, not the input.
    form=[]
    for key in dict.fromkeys(keys):
        if key in NUMBERS:
            label=NUMBERS[key]
            if key=="total_income_yen" and topic=="medical":
                label="総所得金額等（円。給与の額面や手取りではありません）"
            if key=="total_income_yen" and topic in {"dependent","special_relative"}:
                label="対象親族の合計所得金額（円）"
            form.append({"id":key,"kind":"integer","label":label,"max":130 if key.endswith("_age_years") or key=="age_years" else 10**14})
        elif key in FLAGS:
            form.append({"id":key,"kind":"choice","label":FLAGS[key]})
        elif key=="year":
            form.append({"id":key,"kind":"year","label":"対象年分"})
        else:
            form.append({"id":key,"kind":"expenses","label":"対象医療費と、その支出に対応する補てん"})
    return form

def decorate(out):
    fs=fields(out)
    return out|{"qa_fields":fs} if fs else out

def validate_value(field,value):
    kind=field["kind"]
    if value is None:return None
    if kind=="year":
        if type(value) is not int or value not in (2024,2025,2026):raise ValueError("year")
    elif kind=="choice":
        if type(value) is not bool:raise ValueError("choice")
    elif kind=="integer":
        if type(value) is not int or not 0<=value<=field["max"]:raise ValueError("integer")
    else:
        if type(value) is not list or not 1<=len(value)<=12:raise ValueError("expenses")
        for g in value:
            if type(g) is not dict or set(g)!={"paid","reimbursed"}:raise ValueError("expense fields")
            if any(type(n) is not int or not 0<=n<=10**14 for n in g.values()):raise ValueError("expense integer")
    return value

def answer(payload, pages):
    from .oracle import NONPUBLIC_REQUEST,ACTION_REQUEST
    t=time.perf_counter()
    def timed(out):
        return {"elapsed_ms":round((time.perf_counter()-t)*1000),"model_attempted":False,**decorate(out)}
    def hold(reason,text):
        return timed(dialog.reply("ABSTAIN",text,reason))
    if type(payload) is not dict or set(payload)!={"base","steps"}:raise ValueError("followup keys")
    q,year,category,history=engine.clean_input(payload["base"])
    steps=payload["steps"]
    if type(steps) is not list or not 1<=len(steps)<=6:raise ValueError("steps")
    if any(engine.PRIVATE.search(norm(x)) or NONPUBLIC_REQUEST.search(norm(x)) or ACTION_REQUEST.search(norm(x)) for x in [q,*history]):
        return hold("outside_scope","非公開記録や識別情報、外部操作を含む依頼には対応しません。")
    if any("セルフメディケーション" in norm(x) for x in [q,*history]) and dialog.topic_of(q) in {None,"medical"}:
        return hold("outside_scope","通常の医療費控除とセルフメディケーション税制を区別できない場合は、この計算を使いません。")
    if category and category not in {c for p in pages.values() for c in tax_categories(p.get("tax_category"))}:
        raise ValueError("category")
    intake=dialog.case_intake(q,year,category,evaluate)
    _,conflict=engine.resolve_year(q,year,history)
    if (intake is None and conflict) or (intake or {}).get("reason")=="year_unverified":
        return hold("year_unverified","質問と指定された年分を確認してください。")
    confirmed={}
    out=intake or dialog.decide(q,year,history,evaluate) or {}
    for step in steps:
        schema={f["id"]:f for f in fields(out)}
        if not schema or type(step) is not dict or set(step)!=set(schema):raise ValueError("unexpected fields")
        values={k:validate_value(schema[k],v) for k,v in step.items()}
        if any(v is None or (v is False and k!="co_resident_parent") for k,v in values.items()):
            return hold("conditions_not_confirmed","条件を確認できないため、金額や判定は出しません。確認できたら入力を見直してください。")
        year=values.pop("year",year)
        confirmed.update(values)
        out=(dialog.case_intake(q,year,category,evaluate,confirmed_facts=confirmed) if intake is not None
             else dialog.decide(q,year,history,evaluate,confirmed_facts=confirmed)) or {}
    if out.get("decision") in {"ANSWER","CONDITIONAL"}:
        topic=out["topic"]
        primary=pages.get(CODE[topic])
        sources=out.get("sources",[])
        one=next((s for s in sources if primary and s.get("code")==CODE[topic] and s.get("url")==primary.get("url")),None)
        if one is None:return hold("unverified_source","公式資料と照合できなかったため、金額は表示しません。")
        one.update(title=primary.get("title"),law_as_of=primary.get("law_as_of"))
        if topic=="medical":
            section=next((h for h,s in source_sections(primary) if MED_QUOTE in s),None)
            if not section:return hold("unverified_source","医療費控除の計算根拠と照合できませんでした。")
            one.update(heading=section,quote=MED_QUOTE)
        # Only a matching numeric record can persist as the current result.
        out["qa_calculation_topic"]=topic
    if not out: return hold("rule_invalid","入力条件では判定を確認できませんでした。")
    return timed(out)
