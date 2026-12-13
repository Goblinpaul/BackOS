(function(){
const r=e=>{const b=e.getBoundingClientRect();return {x:+b.left.toFixed(1),y:+b.top.toFixed(1),w:+b.width.toFixed(1),h:+b.height.toFixed(1),cx:+(b.left+b.width/2).toFixed(1),cy:+(b.top+b.height/2).toFixed(1),r:+b.right.toFixed(1),b:+b.bottom.toFixed(1)}};
const q=(s,root=document)=>[...root.querySelectorAll(s)];
const o={W:innerWidth,H:innerHeight};
const win=document.querySelector('.win');
if(win){const W=r(win);o.win=W;
 const side=document.querySelector('.side'); if(side){o.side=r(side);}
 o.search=q('.search').map(e=>{const i=e.querySelector('i');return {box:r(e),icon:i?r(i):null}});
 o.acct=q('.acct .appicon').map(r);
 o.items=q('.item').map(e=>({box:r(e),tile:r(e.querySelector('.tile')),txt:e.textContent.trim().slice(0,22)}));
 o.navcap=q('.navcap').map(r); o.h1=q('.tb h1').map(r); o.caps=q('.caps').map(r);
 o.grp=q('.content .grp').map(r); o.sec=q('.sec').map(e=>({box:r(e),t:e.textContent.trim()}));
 o.rows=q('.row').map(e=>{const kids=[...e.children];return {box:r(e),lbl:(e.querySelector('.lbl')||{}).textContent?.trim().slice(0,30),kids:kids.map(k=>({cls:k.className||k.tagName,box:r(k)}))}});
 o.btnrow=q('.content > div[style*="justify-content:flex-end"]').map(e=>({box:r(e),btns:q('.btn',e).map(r)}));
}
const dm={};q('[data-m]').forEach(e=>{(dm[e.dataset.m]=dm[e.dataset.m]||[]).push(r(e))});o.dm=dm;
const pre=document.createElement('pre');pre.id='MEASURE';pre.textContent=JSON.stringify(o);document.body.appendChild(pre);
})();
