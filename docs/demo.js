'use strict';
const $ = (id) => document.getElementById(id);
const cases = {
 medical: [[200000,'医療費20万円・補てんなし'],[250000,'医療費25万円・同じ支出への補てん3万円'],[150000,'医療費15万円・同じ支出への補てん5万円']],
 salary: [[1500000,'年間の給与収入150万円'],[2500000,'年間の給与収入250万円'],[3800000,'年間の給与収入380万円']]
};
let topic = '';
const yen = n => new Intl.NumberFormat('ja-JP').format(n)+'円';
function resetResult(){ $('answer').hidden=true; $('notice').textContent=''; }
for(const button of $('topics').querySelectorAll('button')){
 button.addEventListener('click',()=>{
  topic=button.dataset.topic;
  for(const b of $('topics').querySelectorAll('button'))b.setAttribute('aria-pressed',String(b===button));
  $('details').hidden=false;
  $('year').value='';
  $('case').replaceChildren(new Option('選択',''),...cases[topic].map(([value,label])=>new Option(label,value)));
  $('scope').textContent=topic==='medical'?'総所得金額等は架空の400万円。対象と確認済みの医療費で、通常の医療費控除を選ぶ前提です。':'税引き前の年間給与の合計を使います。所得金額調整控除・特定支出控除の前の金額です。';
  resetResult(); $('year').focus();
 });
}
$('year').addEventListener('change',resetResult);
$('case').addEventListener('change',resetResult);
function source(title, url){
 const u=new URL(url);
 if(u.origin!=='https://www.nta.go.jp')return;
 const a=document.createElement('a');a.href=u.href;a.textContent=title;a.rel='noreferrer noopener';a.target='_blank';
 const li=document.createElement('li');li.append(a);$('sources').append(li);
}
$('submit').addEventListener('click',()=>{
 const row=FIXTURES[topic+'/'+$('year').value+'/'+$('case').value];
 if(!row){$('notice').textContent='年分と架空の条件を選んでください。';return;}
 const med=topic==='medical';
 $('result').textContent=(med?'医療費控除額：':'給与所得金額：')+yen(row[0]);
 $('extra').textContent=(med?'補てん差引後の対象医療費：':'給与所得控除額：')+yen(row[1]);
 $('sources').replaceChildren();
 source(med?'No.1120 医療費控除':'No.1410 給与所得控除',row[2]);
 if(row[3])source('選んだ年分の公式資料',row[3]);
 $('notice').textContent=''; $('answer').hidden=false; $('answer').focus();
});
