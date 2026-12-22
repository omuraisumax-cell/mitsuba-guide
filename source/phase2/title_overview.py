"""Public article navigation; citations are original text, never an eligibility decision."""
import re
from title_search import key, surface_forms, title_text, CODE
from retrieval import source_sections, tax_categories
from . import dialog

# A calculation, factual claim, correction, or personal application is not a title lookup.
CASE = re.compile(r"私(?:の|は|が)|自分(?:の|は|が)|うち(?:の|は)|(?:\d|[一二三四五六七八九十百千万億])[\d,.]*(?:万|億|千)?円|いくら(?:ですか|になる|もらえる)?|何円|計算して|適用でき|該当する|対象になりますか|対象ですか|申告が必要ですか|使えますか|訂正|変更して|前の回答|^それ|^その|^では|^じゃあ|^同じ|この場合|という事例|の場合はどう|買ったら|払ったら|支払ったら|税金(?:が|は)?(?:安く|高く|減る|戻る)|税金安くなる")
BODY_TOPIC = re.compile(r"税|控除|所得|申告|源泉|損金|益金|繰越|償却|課税|租税|贈与|相続|納付|納税|非課税|法定調書|帳簿|還付|確定|扶養|専従|貸倒")
UNRELATED = re.compile(r"猫の散歩|犬の散歩|天気予報|ゲーム攻略|ラーメンの作り方")

def official_title_refs(corpus,q):
    return [{**{k:corpus.pages[i].get(k) for k in ("code","title","url","law_as_of","tax_category")},
             "reference_only":True,"reference_match":"title_literal"}
            for i in corpus.title_index.exact(q)]

def permitted(corpus,i,category):
    return not category or category in tax_categories(corpus.pages[i].get("tax_category"))

def label(page):
    # Existing title already contains the official No. prefix.
    return page["title"] if re.match(r"No\.",page["title"],re.I) else "No."+page["code"]+" "+page["title"]

def _excerpt(page):
    # Only an intact original paragraph or whole consecutive sentences. Never
    # extract a cell, a bare heading, a fragment, or a reformatted table.
    secs=source_sections(page)
    secs.sort(key=lambda x:0 if x[0]=="概要" else 1)
    for h,t in secs:
        if h not in {"概要","制度の概要","制度概要"}:continue
        for para in re.split(r"\n\s*\n",t):
            para=para.strip()
            if not para or "|" in para or re.match(r"^(?:注[：:]|※|（注）|\(注\))",para):continue
            if 25<=len(para)<=650 and para.endswith(("。","ます。")):
                return h,para
            m=re.match(r".{25,649}?。",para,re.S)
            if m and "|" not in m[0]:
                return h,m[0]
    return None

def article(corpus,i,year,category=None):
    p=corpus.pages[i]
    if not permitted(corpus,i,category):return None
    source={k:p.get(k) for k in ("code","title","url","law_as_of","tax_category")}
    e=_excerpt(p)
    warning=["国税庁の公開資料の原文です。全条件・例外や個別の適用可否は、リンク先の本文と適用年分を確認してください。"]
    if year is not None:warning.append("指定年分の適用可否を確認した回答ではありません。")
    if e:
        h,quote=e
        return dialog.reply("ANSWER",quote,"official_title_overview",
            answer_kind="overview",sources=[source|{"heading":h,"quote":quote}],exceptions=warning)
    return dialog.reply("CLARIFY","該当する国税庁の資料を見つけたよ。表や注記を含むため、本文全体を確認してね。",
        "title_reference_only",answer_kind="overview",reference_kind="official_titles",
        candidates=[source|{"reference_only":True}],exceptions=warning)

def is_browse(q,corpus):
    forms=surface_forms(q)
    if not forms or UNRELATED.search(q):return False
    last=forms[-1]
    k=key(last)
    fully=any(k in (corpus.title_index.titles[i],corpus.title_index.full[i]) for i in corpus.title_index.exact(q))
    code=any(CODE.fullmatch(x) for x in forms)
    if fully or code:return True
    return bool(2<=len(k)<=80 and not CASE.search(last) and not re.search(r"[。！？!?\n]",last))

def offer(q,year,corpus,category=None,*,conflict=False):
    if not is_browse(q,corpus):return None
    idx=corpus.title_index
    exact=idx.exact(q)
    forms=surface_forms(q)
    k=key(forms[-1])
    direct=[i for i in exact if k in (idx.titles[i],idx.full[i]) or any((m:=CODE.fullmatch(f)) and m[1]==corpus.pages[i]["code"] for f in forms)]
    if conflict and not direct:return None
    # Preserve every literal hit in the metadata; category and current/historical
    # scope affect only the selectable answers, not ability to find the document.
    pool=[i for i in exact if permitted(corpus,i,category)]
    chosen=[i for i in direct if i in pool]
    if len(chosen)==1:return article(corpus,chosen[0],year,category)
    if len(pool)==1:return article(corpus,pool[0],year,category)
    kind="title_literal"
    if not pool:
        if exact:return None  # title list still shows outside-filter hits
        # Existing body lookup handles these queries with independent source evidence.
        if k in {key("薬局"),key("ドラッグストア")}:return None
        pool=[i for i in idx.aliases(q) if permitted(corpus,i,category)]
        kind="synonym"
    if not pool:
        pool=[i for i in idx.spelling(q) if permitted(corpus,i,category)]
        kind="spelling"
    if not pool:return None
    refs=[{**{k:corpus.pages[i].get(k) for k in ("code","title","url","law_as_of","tax_category")},"reference_only":True,"reference_match":kind} for i in pool]
    # A spelling correction is never silently accepted as an exact match.
    if len(pool)==1 and kind=="synonym":
        return article(corpus,pool[0],year,category)
    prompt="候補の資料が見つかったよ。どの制度について調べたい？"
    if kind=="spelling":prompt="もしかして、この用語のことかな？（表記の違い・誤字の候補）"
    return dialog.reply("CLARIFY",prompt,"title_candidates",reference_kind="official_titles",
        overview_options=[label(corpus.pages[i]) for i in pool[:3]],candidates=refs,
        followup=["資料の候補です。個別の適用条件はまだ判定していません。"])

def select(q,year,corpus,category,selected,conflict=False):
    offered=offer(q,year,corpus,category,conflict=conflict)
    if selected not in (offered or {}).get("overview_options",[]):return None
    for p in corpus.pages:
        if label(p)==selected:return article(corpus,corpus.title_index.codes[p["code"]],year,category)
    return None

def body_browse(q,corpus):
    return is_browse(q,corpus) and bool(BODY_TOPIC.search(q)) and not CASE.search(q) and not re.search(r"税額|控除額|還付額|納税額|金額|計算",q)
