'use strict';
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(()=>{});
const help=document.createElement('details');
const title=document.createElement('summary'); title.textContent='ホーム画面に追加';
const text=document.createElement('p'); text.className='hint'; text.textContent='GalaxyのChromeで、右上の ⋮ →「ホーム画面に追加」→「インストール」。利用時はTailscaleを接続してください。質問や回答を端末に保存しません。';
help.append(title,text);
if(!matchMedia('(display-mode: standalone)').matches) document.querySelector('header').append(help);
let installPrompt;
window.addEventListener('beforeinstallprompt', e=>{
  e.preventDefault(); installPrompt=e;
  const btn=document.createElement('button'); btn.type='button'; btn.textContent='Mitsubaをインストール';
  btn.onclick=async()=>{ const p=installPrompt; installPrompt=null; if(p) await p.prompt(); btn.remove(); };
  help.after(btn);
});
