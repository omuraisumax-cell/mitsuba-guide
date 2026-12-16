'use strict';
const get=id=>document.getElementById(id);
const list=items=>items.map(n=>[String(n),yen(n)]);
const yen=n=>new Intl.NumberFormat('ja-JP').format(n)+'円';
const years={'2024':'令和6年（2024年）','2025':'令和7年（2025年）','2026':'令和8年（2026年）'};
const topics=[['medical','医療費控除を調べたい'],['salary','給与収入から給与所得を調べたい']];
const shortUnknown=['unknown','今はわからない'];
// Only these existing, precomputed fictional cases can reach a result.
const medicalCases={'150000':50000,'200000':0,'250000':30000};
let answers=[];
let started=false;
let matched=[];
function start(text,focus){
 const q=text.normalize('NFKC');
 // Deliberately narrow: static fictional walkthrough, not a tax answer engine.
 const med=/(医療費|病院代|通院費|治療費)/u.test(q);
 const sal=/(給与|給料|年収|源泉徴収票)/u.test(q);
 const special=/(セルフメディ|薬局|市販薬)/u.test(q);
 matched=topics.filter(([id])=>id==='medical'?med&&!special:sal);
 if(special)matched=[];
 started=true;
 answers=matched.length===1?[matched[0][0]]:[];
 get('first-question').value='';
 // Do not echo free text, which might contain private information by mistake.
 get('asked').textContent=matched.length===1?'質問のテーマ：'+matched[0][1]:'質問を受け付けました。';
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
 get('step').textContent=s.caption||'質問 '+(answers.length+1);
 get('prompt').textContent=s.prompt;
 get('explain').textContent=s.note||'';
 get('choices').replaceChildren();
 get('result').hidden=true;
 get('hold-reference').hidden=true;
 get('start-question').hidden=started;
 get('asked').hidden=!started;
 get('back').hidden=answers.length<2 && !(answers.length===1 && matched.length>1);
 get('restart').hidden=!started;
 for(const [value,label] of s.options||[]){
  const b=document.createElement('button');b.type='button';b.textContent=label;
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
 get('amount').textContent=(med?'医療費控除額：':'給与所得金額：')+yen(row[0]);
 get('detail').textContent=med?'補てん差引後の対象医療費：'+yen(row[1]):'給与所得控除額：'+yen(row[1])+'（所得金額調整控除・特定支出控除の適用前）';
 get('facts').replaceChildren();get('sources').replaceChildren();
 item(get('facts'),years[year]);
 if(med){
  item(get('facts'),'総所得金額等：4,000,000円');
  item(get('facts'),'対象医療費：'+yen(Number(caseKey)));
  item(get('facts'),'対応する補てん：'+yen(medicalCases[caseKey]));
 }else item(get('facts'),'年間の給与収入：'+yen(Number(caseKey)));
 link(med?'No.1120 医療費控除':'No.1410 給与所得控除',row[2]);
 if(row[3])link('選んだ年分の公式資料',row[3]);
 get('result').hidden=false;
 if(focus)get('prompt').focus();
}
get('start-question').onsubmit=e=>{e.preventDefault();const q=get('first-question').value.trim();if(q.length>=2)start(q,true);};
get('back').onclick=()=>{if(answers.length>1){answers.pop();draw(true);}else if(matched.length>1){answers=[];draw(true);}};
get('restart').onclick=()=>{answers=[];started=false;matched=[];draw();get('first-question').focus();};
draw();
