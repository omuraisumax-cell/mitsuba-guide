"""Deterministic title retrieval independent of ranking, plus bounded spelling suggestions."""
from collections import defaultdict
import re
import unicodedata

PREFIX = re.compile(r"^\s*(?:no\.\s*)?\d{4}(?:-\d+)?\s+", re.I)
CODE = re.compile(r"^(?:タックスアンサー(?:番号)?\s*)?(?:no\.?\s*|第\s*)?(\d{4}(?:-\d+)?)(?:番(?:号)?)?$", re.I)
CODE_MENTION = re.compile(r"(?:no\.?|タックスアンサー(?:番号)?)\s*(\d{4}(?:-\d+)?)(?![\d-])", re.I)
ORAL = re.compile(r"(?:について(?:の)?|の(?:概要|意味|仕組み)(?:を)?|を|って|とは|は)?(?:ざっくり|簡単に)?(?:教えて(?:ください|ほしい)?|説明して(?:ください)?|知りたい(?:です)?)$|(?:って|とは|は)(?:何(?:ですか)?|なに(?:ですか)?|なんですか|どういうもの|どういう制度|どんな制度)(?:ですか)?$|(?:について|とは)$")
LEAD = re.compile(r"^(?:そもそも|一般的に|まず|ざっくり|簡単に)[、,\s]*")
# Search-only aliases. No rules or figures are inferred from them.
SYNONYMS = {
 "住宅控除": ("住宅借入金等特別控除",), "住宅ローン控除": ("住宅借入金等特別控除",),
 "ローン控除": ("住宅借入金等特別控除",), "住宅ローン減税": ("住宅借入金等特別控除",),
 "ふるさと納税": ("寄附金控除","ふるさと納税"), "寄付金控除": ("寄附金控除",),
 "セルフメディ": ("セルフメディケーション",), "インボイス": ("適格請求書","インボイス"),
 "インボイス制度": ("適格請求書等保存方式",), "白色申告": ("白色申告者",),
 "青色申告": ("青色申告",), "青申": ("青色申告",), "青色控除": ("青色申告特別控除",),
 "源泉票": ("源泉徴収票",), "源泉徴収票": ("源泉徴収票",), "年調": ("年末調整",),
 "還付金": ("還付申告","還付金"), "確申": ("確定申告",), "修正申告": ("確定申告を間違えた","修正申告"),
 "更正請求": ("更正の請求",), "延滞税": ("延滞税",), "重加算": ("重加算税",),
 "定額減税": ("定額減税",), "マイナンバー": ("個人番号","マイナンバー"),
 "雑収入": ("雑所得",), "給料": ("給与所得",), "給料所得": ("給与所得",),
 "住宅ローン": ("住宅借入金等特別控除",), "生命保険控除": ("生命保険料控除",),
 "社会保険控除": ("社会保険料控除",), "地震保険控除": ("地震保険料控除",),
 "配偶者控除特例": ("配偶者特別控除",), "扶養親族控除": ("扶養控除",),
 "退職金": ("退職所得","退職金"), "退職控除": ("退職所得控除",), "年金所得": ("公的年金等","雑所得"),
 "損益繰越": ("損益通算","繰越控除","純損失"), "赤字繰越": ("繰越控除","純損失"),
 "損失繰越": ("繰越控除","純損失"), "繰り越し": ("繰越","繰越し"),
 "繰り戻し": ("繰戻し","繰戻"), "欠損金繰越": ("欠損金の繰越","欠損金の繰越控除"),
 "小規模宅地": ("小規模宅地等",), "相続精算課税": ("相続時精算課税",),
 "生前贈与": ("贈与財産の加算","贈与税"), "相続放棄": ("相続の放棄",),
 "教育資金贈与": ("教育資金の一括贈与",), "結婚子育て資金": ("結婚・子育て資金",),
 "譲渡税": ("譲渡所得",), "空き家特例": ("被相続人の居住用財産","空き家"),
 "3000万円控除": ("3,000万円の特別控除","3,000万円の特別控除の特例"),
 "免税業者": ("免税事業者",), "課税業者": ("課税事業者",),
 "簡易課税": ("簡易課税制度",), "仕入控除": ("仕入税額控除",),
 "2割特例": ("2割特例",), "軽減税率": ("軽減税率制度",),
 "電子帳簿": ("電子帳簿保存",), "役員報酬": ("役員給与",),
 "交際費": ("交際費等",), "減価償却費": ("減価償却",), "貸倒れ": ("貸倒損失","貸倒れ"),
 "源泉税": ("源泉徴収","源泉所得税"), "印紙": ("印紙税","収入印紙"),
 "薬局": ("医療費控除","セルフメディケーション"), "ドラッグストア": ("医療費控除","セルフメディケーション"),
}

# Components are reusable lexical transformations, not question/answer pairs.
# Preserve the original query; expansion only creates additional retrieval cues.
COMPONENTS = {
 "こうじょ":"控除","ふよう":"扶養","しんこく":"申告","げんせん":"源泉","かくてい":"確定",
 "げんかしょうきゃく":"減価償却","かんいかぜい":"簡易課税","ぶんりかぜい":"分離課税",
 "びょういん":"病院","そうぞく":"相続","ぞうよ":"贈与","しょとく":"所得","きゅうよ":"給与",
 "かぜい":"課税","かんぷ":"還付","のうぜい":"納税","じぎょう":"事業","しょうひぜい":"消費税",
 "いりょうひ":"医療費","きそこうじょ":"基礎控除","ふるさとのうぜい":"ふるさと納税",
 "病院代":"医療費","診察代":"医療費","治療代":"医療費","市販薬":"特定一般用医薬品等購入費",
 "ドラッグストア":"特定一般用医薬品","レーシック":"医療費",
 "税金から直接引":"税額控除","所得から引":"所得控除","税控除":"控除",
 "耐震リフォーム":"耐震改修工事","リフォーム":"増改築","住宅控除":"住宅借入金等特別控除",
 "住宅借入控除":"住宅借入金等特別控除","ローンの種類":"対象となる住宅ローン",
 "繰上げ返済":"繰上返済","繰り越し":"繰越","繰り戻し":"繰戻し",
 "自営業":"事業所得","サラリーマン":"給与所得者","会社員":"給与所得者","給料":"給与所得",
 "家賃":"不動産所得","賃貸経営":"不動産所得","相殺":"損益通算","純損失":"純損失 青色申告",
 "株を売":"株式等を譲渡","株を買":"株式等を取得","株の売却":"株式等の譲渡","株の損":"株式等の譲渡損失",
 "売って損":"譲渡損失","売った赤字":"譲渡損失","売却益":"譲渡所得","立木を売":"山林所得",
 "仮想通貨":"暗号資産","副業":"給与所得者 確定申告","亡くなった人":"死亡 準確定申告",
 "申告期限を過ぎ":"期限後申告 確定申告を忘れた","前払い":"予定納税",
 "従業員":"使用人","個人で従業員を雇":"個人事業主","売上":"収入金額",
 "他の所得と分け":"申告分離課税","黒字と赤字":"損益通算",
 "ミニマムタックス":"特定の基準所得金額","年調":"年末調整","やり方":"しかた",
 "講師謝礼":"講演料","謝礼":"報酬","国内を源泉":"国内源泉所得","源泉が必要":"源泉徴収が必要",
 "不動産を売却":"土地建物の譲渡","金の延べ棒":"金地金","譲渡益":"譲渡所得",
 "自宅売却":"マイホームを売った","3,000万控除":"3,000万円の特別控除","3000万控除":"3,000万円の特別控除",
 "土地と建物を交換":"土地建物の交換","発生する条件":"かかる場合","対象財産":"かかる財産",
 "小宅":"小規模宅地等","遺産に係る基礎控除":"相続税の計算 基礎控除",
 "割増し":"割加算","続けて相続":"相次相続","分割払い":"延納","土地で払":"物納",
 "相精":"相続時精算課税","田んぼ":"農地","非上場株":"取引相場のない株式",
 "みなし役員":"役員の範囲","寄付":"寄附","法人が払う税金":"租税公課","ボーナス":"賞与",
 "消費税がかかる期間":"課税期間","不課税取引":"課税の対象とならないもの",
 "住居用賃貸":"住宅の貸付け","会社を作った":"新設法人 基準期間がない法人",
 "いつまでに申告して払":"申告と納税","収入印紙":"課税文書 印紙税",
 "印鑑がない":"契約書の意義","領収書":"受取書","営業ではない":"営業に関しない",
 "帳簿をなく":"帳簿等を消失","帳簿を紛失":"帳簿等を消失",
 "給与の経費":"特定支出控除","給与所得者の経費":"特定支出控除",
 "確申":"確定申告","源泉票":"源泉徴収票","年調":"年末調整",
 "相続精算課税":"相続時精算課税","免税業者":"免税事業者","課税業者":"課税事業者",
 "インボイス":"適格請求書 インボイス","小規模宅地":"小規模宅地等",
 "仕入控除":"仕入税額控除","源泉税":"源泉所得税","役員報酬":"役員給与",
 "税金が戻":"還付申告","税金を返":"還付申告","納期限":"納付期限",
 "セルフメディ":"セルフメディケーション税制","健診":"健康診査","寡婦":"寡婦控除",
 "にーさ":"NISA","ニーサ":"NISA","更生の請求":"更正の請求","開業":"事業を始めた",
 "マル扶":"扶養控除等申告書","丸扶":"扶養控除等申告書","年末調整してもらえる":"年末調整の対象",
 "生活の拠点":"住所 居住者","非居住者って誰":"非居住者","老人ホーム":"老人ホーム 空き家",
 "施設に入":"老人ホーム 入所","空き家特例":"被相続人の居住用財産","店舗兼自宅":"店舗併用住宅",
 "宅値":"宅地","代償金":"代償分割","持分":"持分","出資割合":"負担割合",
 "ろせんか":"路線価","広大地":"地積規模の大きな宅地",
 "宣伝費":"広告宣伝費","福利厚生":"福利厚生費","修繕費":"修繕費 資本的支出",
 "貸し倒れ":"貸倒","貸倒れ":"貸倒","一括評価":"一括評価金銭債権",
 "課税売上の割合":"課税売上割合","請負契約":"請負に関する契約書",
 "契約書コピー":"契約書の写し","契約書のコピー":"契約書の写し",
 "イデコ":"個人型確定拠出年金 小規模企業共済等掛金控除","ideco":"個人型確定拠出年金 小規模企業共済等掛金控除",
 "掛け金":"掛金","障害者手帳":"身体障害者手帳等 障害者控除","手帳の交付":"手帳等の交付",
 "リノベ":"改修","売り直":"買取再販","ローン減税":"住宅借入金等特別控除",
 "持ち分":"持分","離婚":"離婚 財産分与","日本に住んでいない":"非居住者","外国で納めた税":"外国税額控除",
 "海外に引っ越":"国外転出","海外転居":"国外転出","国外転出時課税":"国外転出 譲渡所得",
 "自家消費":"自家消費","家事消費":"自家消費","リバースチャジ":"リバースチャージ",
 "逆課税":"リバースチャージ","名義":"所有","建築中":"建築中の家屋","下取り":"下取り",



}
DOMAIN = re.compile(r"税|所得|控除|申告|源泉|損金|益金|繰越|償却|課税|租税|贈与|相続|納付|納税|非課税|法定調書|帳簿|還付|確定|扶養|専従|貸倒|株式|株を|保険|年金|会計|家賃|報酬|収入|領収書|事業|給料|給与|配当|葬式|お布施|寄付|寄附|副業|住宅ローン|売却|買換|譲渡|土地|退職|財産|経費|青色|白色|インボイス|免税|延納|物納|印紙|純損失|医療費|不動産|役員|利息|支払|契約書|減価|損益|赤字|雇用|従業員|個人番号|資産|消費|取引|年末調整|年調|居住者|開業|代償|遺産|持分|路線価|宅地|接待|交際費|福利厚生|修繕費|引当金|株|セルフメディ|マル扶|空き家|店舗|売った|売る|買取|にーさ|NISA|扶養|請求|事前確定|相続人|出資|贈り物|障害者|手帳|確定拠出|掛金|掛け金|イデコ|ideco|離婚|国外転出|財産分与|自家消費|評価|亡くな|リバースチャージ|リバースチャジ|輸出免税|輸入|広告費|外国法人|建築中")
NON_TAX_MEDICAL = re.compile(r"(?:何錠|何回飲|飲み方|副作用|赤血球|診断結果|治療方法|病気の治し方|医師に相談)")

def component_query(query):
    forms=surface_forms(query)
    text=literal(forms[-1] if forms else query)
    cues=[]
    for old,new in sorted(COMPONENTS.items(),key=lambda x:-len(key(x[0]))):
        atom=literal(old)
        if atom in text:
            # The same everyday word can mean a different tax topic.
            if old=="相殺" and not re.search(r"所得|赤字|損益|損失|黒字|株",query):continue
            if old=="相殺" and "消費税" in query:continue
            if old=="前払い" and re.search(r"家賃|保険|損金|経費",query):continue
            text=text.replace(atom,literal(new))
            cues.extend(new.split())
    # Cross-term decomposition. These are tax vocabulary combinations; a
    # condition is merely a retrieval cue, never an eligibility decision.
    raw=literal(query)
    contextual=(
        (("株","損"),"株式等の譲渡損失"),(("株","取得費"),"株式等の取得費"),
        (("株","無価値"),"価値を失った 株式"),(("株","価値を失"),"価値を失った 株式"),
        (("不動産","申告期限"),"譲渡所得の申告期限"),(("売却","申告期限"),"譲渡所得の申告期限"),
        (("家賃","損金"),"前払費用 損金算入"),(("前払","損金"),"前払費用"),
        (("空き家","施設"),"被相続人 老人ホーム"),
        (("交際費","宣伝"),"交際費等と広告宣伝費"),(("交際費","福利厚生"),"交際費等と福利厚生費"),
        (("契約書","こぴー"),"契約書の写し"),(("年末調整","対象"),"年末調整の対象となる人"),
        (("消費税","割合"),"課税売上割合"),(("住宅","持分"),"住宅の取得資金 負担割合"),
        (("リノベ","家"),"買取再販住宅"),(("不動産屋","売り直"),"買取再販住宅"),
        (("離婚","持ち分"),"離婚 財産分与 共有持分 住宅借入金等特別控除"),
        (("離婚","持分"),"離婚 財産分与 共有持分 住宅借入金等特別控除"),
        (("外国","税"),"外国税額控除"),
        (("海外","株"),"国外転出 譲渡所得等の特例"),
        (("商品","家庭"),"自家消費"),(("商品","自分で使"),"自家消費"),
        (("障害者手帳","申請"),"交付を申請中 障害者控除"),
    )
    for words,expansion in contextual:
        if all(literal(w) in raw for w in words):
            if expansion=="外国税額控除" and re.search(r"免税|輸出|輸入|消費税|ホテル",query):continue
            if "損益通算" in expansion and "消費税" in query:continue
            cues.extend(expansion.split())
    return text,tuple(dict.fromkeys(cues))

def literal(text):
    text=unicodedata.normalize("NFKC",str(text)).casefold()
    return "".join(chr(ord(c)-0x60) if "ァ"<=c<="ヶ" else c for c in text)

def key(text):
    return "".join(c for c in literal(text) if unicodedata.category(c)[0] in {"L","N","M"} or c=="ー")

def title_text(text):
    return PREFIX.sub("",str(text),count=1).strip()

def surface_forms(query):
    s=unicodedata.normalize("NFKC",str(query)).strip()
    trimmed=s.rstrip("。！？?!！? ")
    clean=ORAL.sub("",LEAD.sub("",trimmed)).strip()
    return tuple(dict.fromkeys(x for x in (s,trimmed,clean) if x))

def concepts(query):
    forms=surface_forms(query)
    if not forms:return ()
    a=key(forms[-1])
    return tuple(dict.fromkeys(x for k,vs in SYNONYMS.items() if key(k)==a for x in vs))

def _one_edit(a,b):
    if a==b:return False
    if len(a)==len(b):
        dif=[i for i,(x,y) in enumerate(zip(a,b)) if x!=y]
        return len(dif)==1 or (len(dif)==2 and dif[1]==dif[0]+1 and a[dif[0]]==b[dif[1]] and a[dif[1]]==b[dif[0]])
    if abs(len(a)-len(b))!=1:return False
    if len(a)>len(b):a,b=b,a
    i=0
    while i<len(a) and a[i]==b[i]:i+=1
    return a[i:]==b[i+1:]

class TitleIndex:
    def __init__(self,pages):
        self.pages=list(pages)
        self.full=[key(p["title"]) for p in self.pages]
        self.titles=[key(title_text(p["title"])) for p in self.pages]
        self.literals=[literal(p["title"]) for p in self.pages]
        self.codes={p["code"]:i for i,p in enumerate(self.pages)}
        postings=defaultdict(set)
        for i,t in enumerate(self.full):
            for n in (1,2):
                for g in {t[j:j+n] for j in range(len(t)-n+1)}:postings[g].add(i)
        self.postings=postings

    def lookup(self,fragment):
        k=key(fragment)
        if not k:
            # Punctuation-only literal substrings are still navigable.
            f=literal(fragment)
            return [i for i,t in enumerate(self.literals) if f and f in t]
        gs={k[j:j+2] for j in range(len(k)-1)} if len(k)>=2 else {k}
        sets=sorted((self.postings.get(g,set()) for g in gs),key=len)
        if not sets or not sets[0]:return []
        pool=sets[0].intersection(*sets[1:])
        return sorted((i for i in pool if k in self.full[i]),key=lambda i:(self.titles[i]!=k,self.full[i]!=k,len(self.titles[i]),i))

    def exact(self,query):
        matches={}
        # Include the original fragment before any trimming or oral processing.
        original_key=key(query)
        for i in self.lookup(query):
            matches[i]=(1 if original_key in (self.titles[i],self.full[i]) else 2,-len(original_key),len(self.titles[i]))
        for code in CODE_MENTION.findall(unicodedata.normalize("NFKC",str(query))):
            if code in self.codes:matches[self.codes[code]]=(0,0,0)
        forms=surface_forms(query)
        for form in forms:
            k=key(form)
            m=CODE.fullmatch(form)
            if m and m[1] in self.codes:
                matches[self.codes[m[1]]]=(0,0,0)
            for i in self.lookup(form):
                score=(1 if k in (self.titles[i],self.full[i]) else 2,-len(k),len(self.titles[i]))
                if i not in matches or score<matches[i]:matches[i]=score
        return sorted(matches,key=lambda i:(matches[i],i))

    def aliases(self,query):
        result=[]
        for phrase in concepts(query):
            for i in self.lookup(phrase):
                if i not in result:result.append(i)
        return result

    def spelling(self,query,limit=12):
        forms=surface_forms(query)
        s=key(forms[-1]) if forms else ""
        if not 4<=len(s)<=36 or s.isdigit() or self.exact(query) or self.aliases(query):return []
        # Full title or a substring with at most one insertion/deletion/substitution/
        # transposition. Require an unchanged anchor; never treat it as exact.
        anchors=(s[:len(s)//2],s[len(s)//2:])
        pool=set()
        for a in anchors:
            pool.update(self.lookup(a))
        out=[]
        for i in pool:
            title=self.titles[i]
            full=_one_edit(s,title)
            if not full and len(s)<5:continue
            if full or any(_one_edit(s,title[j:j+n]) for n in (len(s)-1,len(s),len(s)+1) for j in range(max(0,len(title)-n+1))):
                out.append((not full,abs(len(title)-len(s)),i))
        return [i for _,__,i in sorted(out)[:limit]]
