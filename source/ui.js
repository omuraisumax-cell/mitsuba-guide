"use strict";
const get=id=>document.getElementById(id);
const node=(tag,text,cl)=>{const n=document.createElement(tag);if(text)n.textContent=text;if(cl)n.className=cl;return n;};
const history=[];
const displayPrefsKey="mitsuba.reading.v1";
const sizePicker=get("reading-size"),plainPicker=get("reading-plain");
try{
 const saved=JSON.parse(localStorage.getItem(displayPrefsKey)||"null");
 if(["standard","large","extra"].includes(saved?.size))sizePicker.value=saved.size;
 plainPicker.checked=saved?.plain===true;
}catch {}
function applyReading(save){
 document.documentElement.dataset.readingSize=sizePicker.value;
 document.documentElement.dataset.explainTerms=plainPicker.checked?"yes":"no";
 if(save){
  try{localStorage.setItem(displayPrefsKey,JSON.stringify({size:sizePicker.value,plain:plainPicker.checked}));}catch {}
 }
}
applyReading(false);
for(const el of [sizePicker,plainPicker])el.addEventListener("change",()=>applyReading(true));
const taxGlossary=[
 ["給与所得控除","給与収入から、法律で定められた方法で差し引く金額です。"],
 ["医療費控除","一定の医療費について、所得から一定額を差し引く制度です。医療費そのものが戻る制度ではありません。"],
 ["基礎控除","合計所得金額などの条件に応じて、所得から一定額を差し引く制度です。"],
 ["法令等基準日","資料がどの時点の法令等をもとに書かれたかを示す日です。どの年の申告に適用できるかとは別です。"]
];
function renderGlossary(box){
 const visibleText=[...box.querySelectorAll(".conclusion, h2, .answer-sources a, .answer-sources .hint")].map(n=>n.textContent).join("\n");
 const terms=taxGlossary.filter(([term])=>visibleText.includes(term));
 if(!terms.length)return;
 const section=node("section","","reading-glossary");
 const dl=node("dl");
 for(const [term,explanation] of terms)dl.append(node("dt",term),node("dd",explanation));
 section.append(node("h2","用語の補足（Mitsuba）"),dl);
 box.append(section);
}
let activeQA=null;
let activePicker=null;
let openingInterview=false;
fetch("/api/status").then(r=>r.json()).then(s=>{
  get("health").textContent="収録 "+s.count+"件 / "+(s.model?"ルール＋ローカルQwen4":"検証済みルール＋検索")+" / "+(s.answer_mode==="rerank"?"BGE再ランキング（CPU）":s.answer_mode==="e5_hybrid"?"キーワード＋多言語ベクトル検索":s.answer_mode==="hybrid"?"キーワード・ベクトル検索":"キーワード検索（BM25）");
  if(s.intent_model)get("health").textContent+=" / 質問の整理：ローカルQwen4";
  for(const c of s.categories){const o=node("option",c);o.value=c;get("category").append(o);}
}).catch(()=>{get("health").textContent="状態を取得できません。";});
function officialSource(url){
  try {
    const u=new URL(url);
    if(u.origin==="https://www.nta.go.jp"&&!u.username&&!u.password&&/^\/(taxes|users|publication)\//.test(u.pathname))return u;
  } catch {}
  return null;
}
function sourceLink(s,u,matched){
  const quote=typeof s.quote==="string"?s.quote.trim().replace(/\s+/gu," "):"";
  if(matched&&/\.pdf$/i.test(u.pathname)&&Number.isSafeInteger(s.page)&&s.page>0&&!u.hash){
    u.hash="page="+s.page;
  } else if(matched&&!/\.pdf$/i.test(u.pathname)&&!u.hash&&quote.length>=8&&quote.length<=240){
    // Start at the verified quotation where the browser supports text fragments.
    try {u.hash=":~:text="+encodeURIComponent(quote).replace(/-/g,"%2D");} catch {}
  }
  const name=(s.code?"No."+s.code+" ":"")+(s.title||"国税庁の公式資料");
  const a=node("a",name+(s.page?"（PDF "+s.page+"ページ）":s.heading?"（"+s.heading+"）":""));
  a.href=u.href;a.target="_blank";a.rel="noreferrer noopener";
  return a;
}
function renderSources(box,sources,candidates,referenceKind){
  const evidence=node("ul");
  const refs=node("ul");
  for(const [items,verified] of [[sources,true],[candidates,false]]){
    for(const s of items){
      const u=officialSource(s.url);if(!u)continue;
      const matched=verified&&!s.reference_only;
      const item=node("li");
      const passage=!matched&&s.reference_match==="body"&&s.reference_quote;
      item.append(sourceLink(passage?{...s,quote:s.reference_quote}:s,u,matched||Boolean(passage)));
      if(matched){
        if(s.quote)item.append(node("blockquote",s.quote));
        if(s.law_as_of)item.append(node("p","法令等基準日："+s.law_as_of,"hint"));
        evidence.append(item);
      }else{
        if(s.reference_quote)item.append(node("blockquote",s.reference_quote));
        refs.append(item);
      }
    }
  }
  if(evidence.childElementCount){
    const section=node("section","","answer-sources");
    section.append(node("h2","回答の根拠（国税庁）"),evidence);box.append(section);
  }
  if(refs.childElementCount){
    const details=node("details","","reference-sources");
    const visible=referenceKind==="official_passages";
    details.open=visible;
    details.append(node("summary",visible?"国税庁の関連資料（適用条件は未判定）":"関連資料（回答の根拠としては未確認）"),refs);box.append(details);
  }
}
function closeQA(){
 if(activeQA){activeQA.form.remove();activeQA=null;}
 if(activePicker){activePicker.panel.remove();activePicker=null;}
}
function numberInput(max){
 const x=node("input");x.type="text";x.inputMode="numeric";x.required=true;
 x.pattern="[0-9]{1,15}";x.maxLength=String(max).length;x.autocomplete="off";return x;
}
function toInt(x,max){
 const value=x.value;
 if(!/^[0-9]{1,15}$/.test(value)||!Number.isSafeInteger(Number(value))||Number(value)>max){
  x.setCustomValidity("入力できる範囲の整数を、数字だけで入力してください。");x.reportValidity();
  x.addEventListener("input",()=>x.setCustomValidity(""),{once:true});
  throw new Error("input");
 }
 return Number(value);
}
function labeled(text,control){
 const label=node("label",text);label.append(control);return label;
}
function select(options){
 const x=node("select");x.required=true;
 for(const [value,text] of options){const o=node("option",text);o.value=value;x.append(o);}
 return x;
}
function qaField(form,f,index,interview=false){
 const group=node("fieldset","","qa-item");group.dataset.field=f.id;
 group.append(node("legend",interview?f.label:"Q"+(index+1)+"　"+f.label));form.append(group);
 if(f.kind==="integer"){
  const x=numberInput(f.max);group.append(labeled("A　"+(f.id.endsWith("age_years")?"年齢（歳）":"金額（円）"),x));
  return ()=>toInt(x,f.max);
 }
 if(f.kind==="year"){
  const tabs=node("div","","year-tabs");group.append(tabs);
  for(const [year,title] of [[2024,"令和6年"],[2025,"令和7年"],[2026,"令和8年"]]){
   const x=node("input");x.type="radio";x.name="followup-year";x.id="followup-year-"+year;x.required=true;x.value=year;
   const label=node("label",title);label.htmlFor=x.id;tabs.append(x,label);
  }
  return ()=>Number(tabs.querySelector("input:checked").value);
 }
 if(f.kind==="choice"){
  const x=select([["","選んでね"],["yes","はい"],["no","いいえ"],["unknown","わからない"]]);
  group.append(labeled("A　回答",x));
  return ()=>x.value==="unknown"?null:x.value==="yes";
 }
 const rows=node("div","","qa-expenses");
 const add=node("button","別の支出を追加");add.type="button";
 const entries=[];
 function addRow(){
  const wrap=node("fieldset","","qa-pair"), paid=numberInput(10**14), reimb=numberInput(10**14);
  const has=select([["","選択してください"],["none","なし"],["yes","あり"],["unknown","わからない"]]);
  wrap.append(node("legend","支出 "+(entries.length+1)),labeled("支払った対象医療費（円）",paid),labeled("対応する補てん",has));
  const reimLabel=labeled("補てん額（円）",reimb);reimLabel.hidden=true;reimb.disabled=true;wrap.append(reimLabel);
  has.onchange=()=>{const yes=has.value==="yes";reimLabel.hidden=!yes;reimb.disabled=!yes;if(!yes)reimb.value="";reimb.setCustomValidity("");};
  rows.append(wrap);entries.push({paid,reimb,has});add.disabled=entries.length>=12;
 }
 const remove=node("button","最後の支出を取り消す");remove.type="button";
 const sync=()=>{remove.hidden=entries.length<=1;};
 add.onclick=()=>{addRow();sync();};
 remove.onclick=()=>{if(entries.length>1){rows.lastElementChild.remove();entries.pop();add.disabled=false;sync();}};
 addRow();sync();group.append(rows,add,remove);
 return ()=>entries.some(e=>e.has.value==="unknown")?null:entries.map(e=>({paid:toInt(e.paid,10**14),reimbursed:e.has.value==="none"?0:toInt(e.reimb,10**14)}));
}
function interviewControls(form, fields, btn, status, steps, base, topic){
 const marker=node("p","","interview-progress");marker.setAttribute("aria-live","polite");
 const title=node("h3","","interview-question");title.tabIndex=-1;
 const choices=node("div","","interview-picks");
 const picked=node("p","","hint");
 const nav=node("div","","interview-nav");
 const back=node("button","前の質問へ");back.type="button";
 const exit=node("button","聞き取りを終了");exit.type="button";
 nav.append(back,exit);btn.hidden=true;
 form.insertBefore(marker,btn);form.insertBefore(title,btn);form.insertBefore(picked,btn);
 form.insertBefore(choices,btn);form.insertBefore(nav,btn);
 const previous=steps.reduce((n,s)=>n+Object.keys(s).length,0);
 const answers=[];
 let position=0,ready=null,held=false;
 const yearOptions=[[2024,"令和6年（2024年）"],[2025,"令和7年（2025年）"],[2026,"令和8年（2026年）"]];
 function button(label,action){
  const b=node("button",label);b.type="button";
  b.onclick=()=>{if(!btn.disabled&&activeQA?.form===form)action();};
  choices.append(b);return b;
 }
 function hold(note,focus=true){
  held=true;ready=null;
  status.textContent=note;
  choices.replaceChildren();
  button("この質問の選択肢に戻る",()=>show(true));
  back.hidden=position===0;
  if(focus)choices.firstElementChild.focus({preventScroll:true});
 }
 function useExact(){
  const target=topic==="medical"?get("medical-calculator"):topic==="basic"?get("basic-calculator"):null;
  if(target){
   target.open=true;target.scrollIntoView({block:"start"});target.querySelector("summary").focus({preventScroll:true});
   return;
  }
  const input=get("question");
  if(!input.value.trim())input.value=base.question;
  input.focus();
 }
 function choose(value,label){
  answers[position]=[value,label];
  if(position===fields.length-1){
   ready=Object.fromEntries(fields.map((f,i)=>[f.id,answers[i][0]]));
   form.requestSubmit(btn);
  }else{position++;show(true);}
 }
 function show(focus){
  held=false;ready=null;
  const f=fields[position];
  marker.textContent="質問 "+(previous+position+1);
  title.textContent=f.label;
  picked.textContent=position?"ここまで："+answers.slice(0,position).map(a=>a[1]).join(" ／ "):"";
  status.textContent="";
  choices.replaceChildren();back.hidden=position===0;
  if(f.kind==="year"){
   for(const [value,label] of yearOptions)button(label,()=>choose(value,label));
  }else if(f.kind==="choice"){
   button("はい",()=>choose(true,"はい"));
   button("いいえ",()=>f.id==="co_resident_parent"?choose(false,"いいえ"):
    hold("その条件は確認できなかったので、この前提での計算はしないよ。"));
  }else{
   const dedicated=topic==="medical"||topic==="basic";
   button(dedicated?"正確な金額で計算する（専用フォーム）":"正確な値を含めて最初の質問をし直す",useExact);
   if(dedicated)status.textContent="正確な金額が必要なため、選択肢から推測はしないよ。専用フォームの対応年分をご確認ください。";
   else status.textContent="この条件は正確な値が必要。選択肢から推測はしないよ。";
  }
  button("今はわからない",()=>hold("この条件がわかるまでは、金額や適用の可否は出さないよ。"));
  if(focus)title.focus({preventScroll:true});
 }
 back.onclick=()=>{if(!btn.disabled&&position>0){position--;answers.length=position;show(true);}};
 exit.onclick=()=>{
  if(!btn.disabled&&activeQA?.form===form){
   const message=node("p","聞き取りを終了しました。","hint");message.tabIndex=-1;
   form.replaceWith(message);activeQA=null;message.focus({preventScroll:true});
  }
 };
 show(false);
 return ()=>held?null:ready;
}
function renderQA(box,v,base,steps,interview){
 if(!base||!Array.isArray(v.qa_fields)||!v.qa_fields.length)return;
 const form=node("form","","clarification-form");
 form.append(node("h2",interview?"AIインタビュー":"追加質問に答える"));
 // In the interview, confirm the medical eligibility gate before asking for money.
 const fields=interview?[...v.qa_fields].sort((a,b)=>
  Number(b.id==="eligible_and_no_special_scheme")-Number(a.id==="eligible_and_no_special_scheme")):v.qa_fields;
 const getValues=interview?[]:fields.map((f,i)=>qaField(form,f,i));
 const btn=node("button","回答を送る");btn.type="submit";form.append(btn);
 const status=node("p","","qa-status");status.setAttribute("role","status");form.append(status);
 const collect=interview?interviewControls(form,fields,btn,status,steps,base,v.topic):()=>Object.fromEntries(fields.map((f,i)=>[f.id,getValues[i]()]));
 box.append(form);activeQA={form};
 form.addEventListener("submit",async e=>{
  e.preventDefault();if(activeQA?.form!==form||btn.disabled)return;
  let current;
  try{current=collect();}catch{return;}
  if(current===null)return;
  btn.disabled=true;get("send").disabled=true;get("clear").disabled=true;status.textContent="追加の回答を確認しています…";
  try{
   const next=[...steps,current];
   const r=await fetch("/api/followup",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({base,steps:next})});
   if(!r.ok)throw Error("followup");
   const data=await r.json();
   if(data.reason==="conditions_not_confirmed"){status.textContent=ponkunConclusion(data);return;}
   // Do not replay superseded free-text numbers after a structured answer.
   history.length=0;
   form.replaceWith(node("p","項目別の回答を送信済み","hint"));activeQA=null;
   if(data.qa_calculation_topic==="medical"){
    for(const old of get("chat").querySelectorAll("[data-medical-current='yes']")){
      old.dataset.medicalCurrent="no";
      if(old.classList.contains("answer"))old.prepend(node("p","旧結果","hint"));
    }
   }
   revealReply(render(data,base,next,interview));
  }catch{status.textContent="回答を処理できませんでした。入力を確認して再度お試しください。";}
  finally{btn.disabled=false;get("send").disabled=false;get("clear").disabled=false;}
 });
}
// Ponkun Mobile's calm, short plain style; no changes to facts, quotes or links.
const PONKUN_COPY={
 "確認したいことがあります。":"ここだけ確認させて。",
 "医療費控除額の計算に必要な情報が不足しています。":"医療費控除の計算には、あと少し情報が要る。",
 "どの控除か確認させてください。":"どの控除か、先に確認させて。",
 "月の給与や手取りから、年間の給与所得は確定できません。":"月の給与や手取りだけでは、年間の給与所得は出せない。",
 "対象年分が一致しません。":"質問の中で年分が食い違っている。",
 "識別情報は入力しないでください。":"個人を特定できる情報は入れないでね。",
 "条件を確認できないため、金額や判定は出しません。確認できたら入力を見直してください。":"この条件だと、まだ金額や判定は出せない。確認できたら、ここで入力を直せるよ。"
};
function ponkunConclusion(v){
 const text=v.conclusion||"";
 if(Object.hasOwn(PONKUN_COPY,text))return PONKUN_COPY[text];
 if(v.reason==="rule_result")return text.replace("国内居住者の通常の所得税申告という前提での説明です。 ","国内居住者の通常の所得税申告を前提にしている。\n");
 if(v.answer_kind==="overview"){
  return text.replace(/です。/g,"だよ。").replace(/決まります。/g,"決まる。").replace(/引きます。/g,"引く。").replace(/精算します。/g,"精算する。").replace(/確認できます。/g,"確認できる。");
 }
 return text;
}
function renderOverviewPicker(box,v,base){
 const labels=v.overview_options;
 if(!base||!Array.isArray(labels)||labels.length<1||labels.length>3)return;
 const panel=node("section","","overview-picker");
 const list=node("div","","overview-picks");
 const none=node("button","どれでもない");none.type="button";
 const status=node("p");status.setAttribute("role","status");
 panel.append(list,none,status);box.append(panel);activePicker={panel};
 for(const label of labels){
  const btn=node("button",label);btn.type="button";list.append(btn);
  btn.onclick=async()=>{
   if(activePicker?.panel!==panel||btn.disabled)return;
   const buttons=[...panel.querySelectorAll("button"),get("send"),get("clear")];
   for(const b of buttons)b.disabled=true;
   status.textContent="国税庁の根拠を確認中…";
   try{
    const r=await fetch("/api/overview",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({base,label})});
    if(!r.ok)throw Error("selection");
    const data=await r.json();
    if(data.answer_kind!=="overview")throw Error("no cited overview");
    panel.replaceWith(node("p","選んだ項目："+label,"hint"));activePicker=null;
    if(history.length)history[history.length-1]=label+"について教えて";
    revealReply(render(data));
   }catch{status.textContent="根拠を確認できなかった。もう一度選んでね。";}
   finally{for(const b of buttons)b.disabled=false;}
  };
 }
 none.onclick=()=>{
  if(activePicker?.panel!==panel)return;
  panel.replaceWith(node("p","どの制度か、もう少しだけ教えて。","hint"));activePicker=null;
  get("question").focus();
 };
}
function revealReply(article){
 article.classList.add("chat-reply");
 article.tabIndex=-1;
 // Focus the new response, not the composer, so the mobile keyboard stays closed.
 article.focus({preventScroll:true});
 requestAnimationFrame(()=>{
  if(article.isConnected)article.scrollIntoView({block:"start",inline:"nearest"});
 });
}
function render(v,base=null,steps=[],interview=false){
  const box=node("article","",v.status==="hold"?"hold":"answer");
    const labels={ANSWER:"回答",CONDITIONAL:"条件付き説明",CLARIFY:"追加確認",ABSTAIN:"回答保留"};
  box.append(node("h2",(v.reference_kind==="official_passages"?"関連する制度と資料":v.answer_kind==="overview"?"制度の概要":labels[v.decision])|| (v.status==="hold"?"回答保留":"見つかった根拠")),node("p",ponkunConclusion(v),"conclusion"));
  const reasons={missing_facts:"事実不足",insufficient_evidence:"根拠未確認",outside_scope:"対象外または安全上の制限",system_limit:"システム上の制限"};
  if(reasons[v.hold_kind]&&!v.overview_options?.length&&!v.reference_kind)box.append(node("p",reasons[v.hold_kind],"hint"));
  if(v.intent_topic)box.append(node("p","質問の整理："+v.intent_topic+"（Qwen4）","hint"));
  if(v.intent_followup)box.append(node("p","この論点なら確認すること： "+v.intent_followup,"hint"));
  if(v.requested_year)box.append(node("p",(v.answer_kind==="overview"?"選んだ年分：":"対象年分：")+v.requested_year+"年分","hint"));
  for(const [key,title] of [["conditions","適用条件"],["exceptions","例外・注意事項"],["followup","追加で確認すること"]]){
    if(!v[key]?.length||(key==='followup'&&base&&(v.qa_fields?.length||v.overview_options?.length)))continue;
    box.append(node("h2",title));
    const ul=node("ul");
    v[key].forEach(t=>ul.append(node("li",t)));
    box.append(ul);
  }
  if(v.reason==="calculation"){
    box.append(node("p","この試験版の対応範囲なら、下にある医療費控除や基礎控除のフォームで条件を確認して計算できます。","hint"));
  }
  renderQA(box,v,base,steps,interview);
  renderOverviewPicker(box,v,base);
  renderSources(box,v.sources||[],v.candidates||[],v.reference_kind);
  renderGlossary(box);
  box.append(node("p","応答 "+(v.elapsed_ms/1000).toFixed(2)+" 秒","hint"));
  renderCalculationTrace(box,v.calculation_trace);
  if(v.qa_calculation_topic==="medical")box.dataset.medicalCurrent="yes";
  get("chat").append(box);return box;
}
get("query").addEventListener("submit",async e=>{
 e.preventDefault();
 const btn=get("send"),q=get("question").value.trim();
 if(q.length<2||btn.disabled)return;
 const guidedStarter=openingInterview;
 closeQA();
 get("guided-start").hidden=true;
 get("question").blur();
 const year=null,category=get("category").value||null;
 get("chat").append(node("article",q,"question"));
 btn.disabled=true;get("clear").disabled=true;get("progress").textContent="根拠資料を検索・確認しています…";
 try{
 const base={question:q,year,category:guidedStarter?null:category,history:guidedStarter?[]:history.slice(-8)};
 const r=await fetch("/api/ask",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(base)});
 const data=await r.json();if(!r.ok) throw Error(data.error||"通信エラー");
 const label=["給与所得控除","医療費控除","所得税率","確定申告の要否"].includes(data.intent_history_topic)?data.intent_history_topic:"";
 const formBase=label?{...base,question:q+"。確認したい論点："+label}:base;
 revealReply(render(data,formBase,[],true));
 if(!["privacy","nonpublic_records","external_action"].includes(data.reason)){
  const m=label?q+"。確認したい論点："+label:q;
  history.push(m.length<=800?m:q);if(history.length>8)history.shift();
 }
 get("question").value="";
 }catch(err){
  const error=node("article","処理できませんでした。再度お試しください。","hold");
  get("chat").append(error);revealReply(error);
 }
 finally{btn.disabled=false;get("clear").disabled=false;get("progress").textContent="";}
});
get("clear").addEventListener("click",()=>{
 closeQA();history.length=0;get("chat").replaceChildren();get("question").value="";
 get("guided-start").open=false;get("guided-start").hidden=false;get("guided-status").textContent="";
 get("question").focus();
});
const starterQuestions=new Map([
 ["medical","医療費控除額を計算したい"],
 ["salary","給与所得控除はいくら？"],
 ["basic","基礎控除って何ですか？"]
]);
for(const button of get("guided-start").querySelectorAll("[data-starter]")){
 button.addEventListener("click",()=>{
  if(get("send").disabled)return;
  const input=get("question");
  if(input.value.trim()){
   get("guided-status").textContent="入力中の質問を残しました。下の「質問する」から送れます。";
   return;
  }
  const prompt=starterQuestions.get(button.dataset.starter);
  if(!prompt)return;
  input.value=prompt;
  openingInterview=button.dataset.starter!=="basic";
  try{get("query").requestSubmit(get("send"));}finally{openingInterview=false;}
 });
}
const med=get("medical-form");
function medicalRow(){
 const rows=get("medical-rows"); if(rows.childElementCount>=12)return;
 const pair=node("div","","medical-pair");
 for(const [key,title] of [["paid","支払った対象医療費（円）"],["reimbursed","その支出の補てん（円）"]]){
  const label=node("label",title+" ");
  const inp=node("input"); inp.type="number"; inp.min="0"; inp.max="10000000000"; inp.step="1"; inp.inputMode="numeric"; inp.required=true; inp.dataset.key=key;
  if(key==="reimbursed")inp.value="0";
  label.append(inp);pair.append(label);
 }
 rows.append(pair);
}
medicalRow();
get("medical-add").addEventListener("click",medicalRow);
med.addEventListener("submit",async e=>{
 e.preventDefault();
 const out=get("medical-result");
 const expenses=[...get("medical-rows").children].map(row=>Object.fromEntries([...row.querySelectorAll("input")].map(x=>[x.dataset.key,Number(x.value)])));
 const payload={year:2025,gross_income:Number(get("medical-income").value),expenses,eligible_and_no_special_scheme:get("medical-confirm").checked};
 out.textContent="計算中";
 try{
  const res=await fetch("/api/calculate/medical",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
  const data=await res.json();if(!res.ok||data.status!=="calculated")throw Error("calculation refused");
  out.replaceChildren(node("p","医療費控除額： "+data.deduction_yen.toLocaleString("ja-JP")+" 円"),node("p","対象の補てん差引後 "+data.net_expenses_yen.toLocaleString("ja-JP")+" 円 / 差し引く基準額 "+data.threshold_yen.toLocaleString("ja-JP")+" 円","hint"));
  for(const url of data.sources||[]){
   const u=new URL(url); if(u.protocol!=="https:"||u.hostname!=="www.nta.go.jp")continue;
   const a=node("a",u.pathname.endsWith("1120.htm")?"国税庁 No.1120":"国税庁 令和7年分の手引");a.href=u.href;a.target="_blank";a.rel="noopener noreferrer";out.append(a," ");
  }
 }catch{out.textContent="この入力では計算を確定できません。金額や対象年分を確認してください。";}
});

const basic=get("basic-form");
basic.addEventListener("submit",async e=>{
 e.preventDefault();
 const out=get("basic-result");
 out.textContent="該当する行と年分を照合中";
 try{
  const res=await fetch("/api/calculate/basic-deduction",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({year:Number(get("basic-year").value),total_income:Number(get("basic-income").value),ordinary_return_confirmed:get("basic-confirm").checked})});
  const d=await res.json();
  if(!res.ok||typeof d.yen!=="number"||d.source_code!=="1199")throw Error("unavailable");
  const a=node("a","国税庁 No.1199");a.href="https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/1199.htm";a.target="_blank";a.rel="noopener noreferrer";
  out.replaceChildren(node("p",d.year+"年分の基礎控除： "+d.yen.toLocaleString("ja-JP")+" 円"),node("p",d.column+" / "+d.income_band+"（法令等基準日："+d.law_as_of+"）","hint"),node("p",d.scope,"hint"),a);
 }catch{out.textContent="この年分・条件では基礎控除額を確定できません。公式資料をご確認ください。";}
});


function renderCalculationTrace(box, trace){
  if(trace?.topic!=="medical" || !Array.isArray(trace.events))return;
  for(const old of get("chat").querySelectorAll("[data-medical-current='yes']")){
    old.dataset.medicalCurrent="no";
    old.prepend(node("p","旧結果（これ以降の計算には使用しないでください）","hint"));
    old.classList.add("hold");
  }
  box.dataset.medicalCurrent="yes";
  if(!trace.events.length)return;
  const names={tax_year:"対象年分",total_income_yen:"総所得金額等",expenses:"対象支出と対応する補てん額"};
  const yen=n=>Number.isInteger(n)?n.toLocaleString("ja-JP")+"円":"未確定";
  const value=(key,v)=>{
    if(v===null||v===undefined)return "未確定";
    if(key==="tax_year")return v+"年分";
    if(key==="expenses")return v.map((g,i)=>"支出"+(i+1)+" "+yen(g.paid)+"／補てん "+yen(g.reimbursed)).join("、");
    return yen(v);
  };
  const d=node("details");
  d.append(node("summary","訂正前後と計算履歴（この会話だけ）"));
  const ul=node("ul");
  for(const e of trace.events){
    const line=node("li");
    line.append(node("p",(e.current?"今回":"過去・参照のみ")+"："+(Number.isInteger(e.deduction_yen)?"控除額 "+yen(e.deduction_yen):"確定額なし")));
    const facts=Object.entries(e.input||{}).map(([k,v])=>names[k]+" "+value(k,v)).join("／");
    if(facts)line.append(node("p",facts,"hint"));
    for(const a of (e.changes||[])){
      line.append(node("p",names[a.field]+"："+value(a.field,a.before)+" → "+value(a.field,a.after),"hint"));
    }
    ul.append(line);
  }
  d.append(ul);
  box.append(d);
  const latest=trace.events.at(-1);
  if(latest?.changes?.length&&!Number.isInteger(latest?.deduction_yen)){
    box.append(node("p","訂正後の金額はまだ確定していません。最新の情報を下の医療費控除の専用フォームに入力して確認してください。","hint"));
  }
}
