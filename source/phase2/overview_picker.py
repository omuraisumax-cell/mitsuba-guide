"""Retrieve checked tax concepts, not tax conclusions; ask the user to disambiguate."""
import re
import threading
from retrieval import tax_categories
from . import dialog
from .concept_overview import ARTICLES, INCOME, reference, overview

REQUEST=re.compile(r"(?:について|の(?:こと|概要|意味|仕組み)を|を)?(?:ざっくり|簡単に)?(?:教えて(?:ください|ほしい)?|説明して(?:ください)?|知りたい(?:です)?)$|(?:って|とは|は)(?:何(?:ですか)?|なに(?:ですか)?|なんですか|どういうもの|どんな制度)(?:ですか)?$|とは$")
CASE=re.compile(r"\d|いくら|何円|税額|控除額|還付額|納税額|計算|判定|該当|適用でき|対象になる|対象ですか|使える|私の|自分の|うちの|今年|去年|来年|年分|何年|会社名|他人|住民税|法人税|消費税|[。、!?！？\n]")
DOMAIN=re.compile(r"税|所得|控除|還付|申告|給与|給料|退職金|配当|預金|預け|保険料|住宅ローン|ふるさと|山林|立木|家賃|(?:株|利息|土地|家|建物|マンション).{0,16}(?:お金|収入|貸|売)")
# Short search wording only, never shown as evidence or supplied to a calculator.
GLOSS={
 "利子所得":"預貯金 預金 利息 利子 銀行にお金を預けてもらうお金",
 "配当所得":"会社の株 株主 株を持ってもらうお金 利益の分配 株の配当",
 "不動産所得":"土地 家 マンション 部屋を貸してもらうお金 家賃 地代 貸し付け",
 "事業所得":"商売 営業 自営業 店 事業をして得る収入",
 "給与所得":"会社からもらう給料 勤務先の賃金 月給 賞与 ボーナス",
 "退職所得":"会社を辞めたときにもらう退職金 退職一時金",
 "山林所得":"山の木を伐採して売る 立木を売る 山林の木の収入",
 "譲渡所得":"土地や建物 資産を売った利益 売却 譲渡",
 "一時所得":"懸賞の賞金 賞金 一回きり 営利目的ではない",
 "雑所得":"原稿料 年金 副収入 その他の所得 雑収入",
 "住宅ローン控除":"家を買う マイホーム 借入 住宅購入 家のローン 年末残高",
 "医療費控除":"病院 通院 治療費 歯医者 医療費を払ったときの控除",
 "地震保険料控除":"地震の保険料 損害保険 地震保険 掛金",
 "バリアフリー改修の控除":"家を改修 バリアフリー 手すり 段差 工事 リフォーム",
 "住宅耐震改修特別控除":"家を改修 耐震 改修 地震に備える 工事 リフォーム",
 "生命保険料控除":"生命保険 医療保険 個人年金 保険の掛金 払った保険料",
 "社会保険料控除":"年金 健康保険 国保 介護保険 社会保険の掛金 払った保険料",
}
FAMILIES=(
 (re.compile(r"^(?:ローン控除|ローン減税)$"),("住宅ローン控除",)),
 (re.compile(r"^(?:保険|保険料)(?:を(?:払っ|支払っ)た(?:とき)?の|の|で)?控除$"),("社会保険料控除","生命保険料控除","地震保険料控除")),
 (re.compile(r"^(?:家|自宅|住宅)の(?:税金の)?控除$"),("住宅ローン控除","バリアフリー改修の控除","住宅耐震改修特別控除")),
)
class Picker:
    def __init__(self,corpus):
        self.corpus=corpus
        self._lock=threading.Lock()
        self._prepared=None

    def options(self,q,category=None):
        s=dialog.normal(q).rstrip("。!?！？").strip()
        m=REQUEST.search(s)
        if not m:return []
        query=s[:m.start()].strip()
        if not 3<=len(query)<=56 or CASE.search(query) or not DOMAIN.search(query):return []
        pages=self.corpus.pages_by_code
        for pattern,labels in FAMILIES:
            if pattern.fullmatch(query):
                return [k for k in labels if reference(k,pages,category)]
        enc=getattr(self.corpus.embedding,"encoder",None)
        if enc is None:return []
        with self._lock:
            if self._prepared is None:
                rows=[]
                for k in dict.fromkeys((*ARTICLES,*INCOME)):
                    data=reference(k,pages)
                    if data:rows.append((k,data[1]["code"],k+" "+GLOSS.get(k,"")+" "+data[0][:180]))
                if not rows:return []
                mat=enc.encode([row[2] for row in rows],"passage")
                self._prepared=(rows,mat)
            rows,mat=self._prepared
            scores=mat@enc.encode([query],"query")[0]
            ranks=sorted(((float(score),row[0]) for row,score in zip(rows,scores,strict=True)
                          if not category or category in tax_categories(pages[row[1]].get("tax_category"))),reverse=True)
        if not ranks or ranks[0][0]<.846:return []
        best=ranks[0][0]
        return [k for score,k in ranks if score>=max(.846,best-.028)][:3]

    def offer(self,q,category=None):
        options=self.options(q,category)
        if not options:return None
        return dialog.reply("CLARIFY","近い候補がある。どの話かな？","ambiguous_concept",
                            overview_options=options,
                            followup=["ボタンが見えない場合は、Mitsubaを開き直してね。", *options])
