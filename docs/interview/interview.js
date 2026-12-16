'use strict';
const get=id=>document.getElementById(id);
const english=Object.freeze({
 "架空ケースの体験デモ": "FICTIONAL CASE DEMO",
 "AIインタビュー": "AI Interview",
 "最初だけ自由に質問。その後は、Mitsubaからの確認に選択肢で答えます。": "Write your first question, then tap an option to answer each follow-up.",
 "体験デモ": "Demo navigation",
 "従来の試算デモへ": "Original estimator (Japanese)",
 "最初の質問": "Your first question",
 "質問する": "Ask",
 "架空デモで対応するテーマは医療費控除と給与所得。個人情報は入れないでください。": "This fictional demo covers medical expense deductions and employment income. Do not enter personal information.",
 "国税庁 No.1131：2つの制度の選び方": "Japan NTA No. 1131: Choosing between the two schemes (Japanese)",
 "確認した架空の条件": "Fictional details you confirmed",
 "根拠資料（国税庁）": "Official sources (Japan National Tax Agency)",
 "前の質問へ": "Previous question",
 "最初からやり直す": "Start over",
 "このページは架空ケース専用です。最初の質問はブラウザー内でキーワードを照合するだけです。AIは呼び出さず、入力の保存や外部送信もありません。実際の金額では計算しません。税額・還付額や申告の可否は判定しません。国税庁の公式サービスではありません。": "This demo uses fictional examples only. Keywords in your first question are matched in your browser. No AI is called and your input is neither saved nor sent anywhere. The demo does not calculate using real amounts, estimate tax or refunds, or determine whether you need to file. It is not an official service of Japan’s National Tax Agency.",
 "公開ソースを見る": "View the public source code",
 "令和6年（2024年）": "2024 (Reiwa 6)",
 "令和7年（2025年）": "2025 (Reiwa 7)",
 "令和8年（2026年）": "2026 (Reiwa 8)",
 "医療費控除を調べたい": "Explore the medical expense deduction",
 "給与収入から給与所得を調べたい": "Explore employment income after the salary deduction",
 "今はわからない": "I don’t know yet",
 "質問のテーマ：": "Topic: ",
 "質問を受け付けました。": "Question received.",
 "質問 ": "Question ",
 "ここで保留": "Paused",
 "条件を確認できるまでは、試算しません": "No estimate until the details are confirmed",
 "この公開デモで試せるのは医療費控除と給与所得の架空ケースだけです。別の質問は試算しません。": "This public demo covers fictional cases about medical expense deductions and employment income only. It will not estimate anything for other questions.",
 "はじめに": "Getting started",
 "何を調べたいですか？": "What would you like to explore?",
 "上に質問を書くか、下のサンプルを選んでね。": "Enter a question above, or select a sample below.",
 "どちらについて確認したいですか？": "Which topic would you like to explore?",
 "どちらでもない": "Neither of these",
 "どの年分ですか？": "Which tax year?",
 "対象年分がわからないと、適用する資料を決められません。": "The applicable source depends on the tax year.",
 "税引き前の年間給与はいくらですか？": "What is the annual gross salary?",
 "手取りではなく、1年分の額面です。": "Use annual pay before tax, not take-home pay. Pick a fictional amount below.",
 "年間の給与収入がわからないと、給与所得を試算できません。": "Annual gross salary is needed to estimate employment income.",
 "対象の医療費を集計し、通常の医療費控除を選びますか？": "Have you totaled the eligible expenses and chosen the standard medical expense deduction?",
 "セルフメディケーション税制とは別の制度です。総所得金額等は、架空の例として400万円に固定しています。": "This is separate from the self-medication tax scheme. For this fictional case, the total income used in the calculation is fixed at ¥4,000,000.",
 "確認した": "Yes, confirmed",
 "条件に当てはまらない": "No, these conditions do not apply",
 "どちらの制度かわからない": "I’m not sure which scheme applies",
 "通常の医療費控除を前提にできない場合は、次の金額確認に進みません。": "We won’t ask for amounts unless the standard medical expense deduction is confirmed.",
 "この医療費に対応する保険金などの補てんはありますか？": "Was any of this medical expense reimbursed, for example by insurance?",
 "あり": "Yes",
 "なし": "No",
 "補てんの有無がわかるまでは、医療費控除額を試算しません。": "We need to know whether any of the expense was reimbursed before estimating the deduction.",
 "対象の医療費はいくらですか？": "What was the amount of eligible medical expenses?",
 "補てんの有無に合った架空ケースを表示しています。": "These fictional amounts match the reimbursement option you selected.",
 "支払った対象医療費が確認できません。": "The eligible medical expenses paid could not be confirmed.",
 "この支出に対する補てん額はいくらですか？": "How much of this expense was reimbursed?",
 "選んだ架空ケースに対応する金額です。": "This amount belongs to the fictional case you selected.",
 "補てんを差し引いた金額を確かめてから試算します。": "Confirm the reimbursement amount before estimating the deduction.",
 "この組み合わせの架空データはありません。": "There is no fictional case for this combination.",
 "聞き取り完了": "Interview complete",
 "確認した条件での試算": "Estimate for the confirmed details",
 "選択した架空ケースに事前に用意した結果です。": "This result was prepared in advance for the fictional case you selected.",
 "医療費控除額：": "Medical expense deduction: ",
 "給与所得金額：": "Employment income after salary deduction: ",
 "補てん差引後の対象医療費：": "Eligible medical expenses after reimbursement: ",
 "給与所得控除額：": "Employment income deduction: ",
 "（所得金額調整控除・特定支出控除の適用前）": " (before any income adjustment or specified expense deduction)",
 "総所得金額等：4,000,000円": "Total income used in the calculation: ¥4,000,000",
 "対象医療費：": "Eligible medical expenses: ",
 "対応する補てん：": "Reimbursement for these expenses: ",
 "年間の給与収入：": "Annual gross salary: ",
 "No.1120 医療費控除": "No. 1120: Medical Expense Deduction (Japanese)",
 "No.1410 給与所得控除": "No. 1410: Employment Income Deduction (Japanese)",
 "選んだ年分の公式資料": "Official material for the selected tax year (Japanese)"
});
let language=new URLSearchParams(location.search).get('lang')==='en'?'en':'ja';
const t=key=>language==='en'&&Object.hasOwn(english,key)?english[key]:key;
const translatable=[...document.querySelectorAll('[data-t]')].map(el=>[el,el.textContent]);
function applyLanguage(){
 document.documentElement.lang=language;
 document.title=language==='en'?'Mitsuba | AI Interview Demo':'Mitsuba | AIインタビュー体験';
 get('interview-language').value=language;
 document.querySelector('.demo-nav').setAttribute('aria-label',t('体験デモ'));
 for(const [el,ja] of translatable)el.textContent=t(ja);
}

const list=items=>items.map(n=>[String(n),yen(n)]);
const yen=n=>language==='en'?'¥'+new Intl.NumberFormat('en').format(n):new Intl.NumberFormat('ja-JP').format(n)+'円';
const years={'2024':'令和6年（2024年）','2025':'令和7年（2025年）','2026':'令和8年（2026年）'};
const topics=[['medical','医療費控除を調べたい'],['salary','給与収入から給与所得を調べたい']];
const shortUnknown=['unknown','今はわからない'];
// Only these existing, precomputed fictional cases can reach a result.
const medicalCases={'150000':50000,'200000':0,'250000':30000};
let answers=[];
let started=false;
let matched=[];
function start(text,focus){
 const q=text.normalize('NFKC').toLowerCase();
 // Deliberately narrow: static fictional walkthrough, not a tax answer engine.
 const med=/(医療費|病院代|通院費|治療費|\b(?:medical|hospital|dental)\s+(?:expenses?|deductions?|bills?|costs?)\b)/u.test(q);
 const sal=/(給与|給料|年収|源泉徴収票|\b(?:salar(?:y|ies)|employment income|gross (?:pay|wages)|payroll)\b)/u.test(q);
 const special=/(セルフメディ|薬局|市販薬|\b(?:self[ -]medication|pharmacy|over[ -]the[ -]counter)\b)/u.test(q);
 matched=topics.filter(([id])=>id==='medical'?med&&!special:sal);
 if(special)matched=[];
 started=true;
 answers=matched.length===1?[matched[0][0]]:[];
 get('first-question').value='';
 // Do not echo free text, which might contain private information by mistake.

 draw(focus);
}
function item(parent,text){
 const li=document.createElement('li');li.textContent=text;parent.append(li);return li;
}
function link(label,url){
 const u=new URL(url);
 if(u.origin!=='https://www.nta.go.jp')return;
 const a=document.createElement('a');a.href=u.href;a.textContent=label;a.rel='noreferrer noopener';a.target='_blank';
 item(get('sources'),'').append(a);
}
function show(s,focus){
 get('step').textContent=s.caption?t(s.caption):t('質問 ')+(answers.length+1);
 get('asked').textContent=matched.length===1?t('質問のテーマ：')+t(matched[0][1]):t('質問を受け付けました。');
 get('prompt').textContent=t(s.prompt);
 get('explain').textContent=t(s.note||'');
 get('choices').replaceChildren();
 get('result').hidden=true;
 get('hold-reference').hidden=true;
 get('start-question').hidden=started;
 get('asked').hidden=!started;
 get('back').hidden=answers.length<2 && !(answers.length===1 && matched.length>1);
 get('restart').hidden=!started;
 for(const [value,label] of s.options||[]){
  const b=document.createElement('button');b.type='button';b.textContent=t(label);
  b.onclick=()=>{
   if(!started){start(label,true);return;}
   if(value==='unknown-topic'){unmatched(true);return;}
   answers.push(value);draw(true);
  };
  get('choices').append(b);
 }
 if(focus)get('prompt').focus();
}
function hold(note,focus){
 show({caption:'ここで保留',prompt:'条件を確認できるまでは、試算しません',note},focus);
}
function unmatched(focus){
 hold('この公開デモで試せるのは医療費控除と給与所得の架空ケースだけです。別の質問は試算しません。',focus);
}
function draw(focus=false){
 const [topic,year,third,fourth,paid,benefit]=answers;
 if(!topic){
  if(!started){show({caption:'はじめに',prompt:'何を調べたいですか？',note:'上に質問を書くか、下のサンプルを選んでね。',options:topics},focus);return;}
  if(!matched.length){unmatched(focus);return;}
  show({prompt:'どちらについて確認したいですか？',options:[...matched,['unknown-topic','どちらでもない']]},focus);return;
 }
 if(!year){show({prompt:'どの年分ですか？',options:[...Object.entries(years),shortUnknown]},focus);return;}
 if(year==='unknown'){hold('対象年分がわからないと、適用する資料を決められません。',focus);return;}
 if(topic==='salary'){
  if(!third){show({prompt:'税引き前の年間給与はいくらですか？',note:'手取りではなく、1年分の額面です。',options:[...list([1500000,2500000,3800000]),shortUnknown]},focus);return;}
  if(third==='unknown'){hold('年間の給与収入がわからないと、給与所得を試算できません。',focus);return;}
  finish(topic,year,third,focus);return;
 }
 if(!third){show({prompt:'対象の医療費を集計し、通常の医療費控除を選びますか？',note:'セルフメディケーション税制とは別の制度です。総所得金額等は、架空の例として400万円に固定しています。',options:[['yes','確認した'],['no','条件に当てはまらない'],['unknown','どちらの制度かわからない']]},focus);return;}
 if(third!=='yes'){hold('通常の医療費控除を前提にできない場合は、次の金額確認に進みません。',focus);get('hold-reference').hidden=false;return;}
 if(!fourth){show({prompt:'この医療費に対応する保険金などの補てんはありますか？',options:[['yes','あり'],['none','なし'],shortUnknown]},focus);return;}
 if(fourth==='unknown'){hold('補てんの有無がわかるまでは、医療費控除額を試算しません。',focus);return;}
 if(!paid){show({prompt:'対象の医療費はいくらですか？',note:'補てんの有無に合った架空ケースを表示しています。',options:[...list(fourth==='yes'?[150000,250000]:[200000]),shortUnknown]},focus);return;}
 if(paid==='unknown'){hold('支払った対象医療費が確認できません。',focus);return;}
 if(fourth==='yes'){
  if(!benefit){show({prompt:'この支出に対する補てん額はいくらですか？',note:'選んだ架空ケースに対応する金額です。',options:[...list([medicalCases[paid]]),shortUnknown]},focus);return;}
  if(benefit==='unknown'){hold('補てんを差し引いた金額を確かめてから試算します。',focus);return;}
  if(Number(benefit)!==medicalCases[paid]){hold('この組み合わせの架空データはありません。',focus);return;}
 }
 finish(topic,year,paid,focus);
}
function finish(topic,year,caseKey,focus){
 const row=FIXTURES[topic+'/'+year+'/'+caseKey];
 if(!row){hold('この組み合わせの架空データはありません。',focus);return;}
 const med=topic==='medical';
 show({caption:'聞き取り完了',prompt:'確認した条件での試算',note:'選択した架空ケースに事前に用意した結果です。'},false);
 get('amount').textContent=t(med?'医療費控除額：':'給与所得金額：')+yen(row[0]);
 get('detail').textContent=med?t('補てん差引後の対象医療費：')+yen(row[1]):t('給与所得控除額：')+yen(row[1])+t('（所得金額調整控除・特定支出控除の適用前）');
 get('facts').replaceChildren();get('sources').replaceChildren();
 item(get('facts'),t(years[year]));
 if(med){
  item(get('facts'),t('総所得金額等：4,000,000円'));
  item(get('facts'),t('対象医療費：')+yen(Number(caseKey)));
  item(get('facts'),t('対応する補てん：')+yen(medicalCases[caseKey]));
 }else item(get('facts'),t('年間の給与収入：')+yen(Number(caseKey)));
 link(t(med?'No.1120 医療費控除':'No.1410 給与所得控除'),row[2]);
 if(row[3])link(t('選んだ年分の公式資料'),row[3]);
 get('result').hidden=false;
 if(focus)get('prompt').focus();
}
get('start-question').onsubmit=e=>{e.preventDefault();const q=get('first-question').value.trim();if(q.length>=2)start(q,true);};
get('back').onclick=()=>{if(answers.length>1){answers.pop();draw(true);}else if(matched.length>1){answers=[];draw(true);}};
get('restart').onclick=()=>{answers=[];started=false;matched=[];draw();get('first-question').focus();};
get('interview-language').onchange=e=>{language=e.target.value==='en'?'en':'ja';applyLanguage();draw();};
applyLanguage();
draw();
