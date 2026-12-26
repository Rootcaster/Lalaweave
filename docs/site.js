const $=s=>document.querySelector(s),photo=$('#photo img'),dialog=$('dialog')
const views=[
['comparaison','Comparaison des deux coupes et options de visibilité de la tenue Sosick de Kata',$('#caption').textContent],
['textures','Aperçu de la tenue avec ses textures','Active « Textures » pour voir les matières disponibles. Les teintures et certains effets du jeu peuvent différer.'],
['retouches','Panneau de sélection des pièces à retoucher','Repère la pièce à modifier grâce aux miniatures. Sélectionne-la pour accéder aux outils de déplacement, de rotation et de lissage.'],
['preparation','Choix des tailles et des morphologies','Choisis une taille pour chaque pièce et sélectionne les morphologies à inclure dans ton export.']]
const picks=document.querySelectorAll('#picks button')
galleries.fr=views.map(([,alt,caption],i)=>[picks[i].textContent,alt,caption])
const changes=[]
function register(el,values,attr){
 const set=value=>attr?el.setAttribute(attr,value):el.innerHTML=value
 const fr=attr?el.getAttribute(attr):el.innerHTML
 changes.push(lang=>set(({fr,en:values[0],de:values[1]})[lang]))
}
for(const [selector,values] of Object.entries(translations)) register($(selector),values)
document.querySelectorAll('details summary,details p').forEach((el,i)=>register(el,faq[i]))
register($('meta[name="description"]'),['Tailor female Hyur outfits to your female Lalafell using FluxHD2. Explore Lalaweave for Windows and Linux and learn how to convert PMP files.','Passe Outfits für weibliche Hyuran an deine weibliche Lalafell mit FluxHD2 an. Entdecke Lalaweave für Windows und Linux und lerne, PMP-Dateien zu konvertieren.'],'content')
register($('#language'),['Language','Sprache'],'aria-label')
register($('#atelier'),['Lalaweave screenshots','Lalaweave-Screenshots'],'aria-label')
for(const id of ['#photo','#zoom']) register($(id),['Enlarge screenshot','Screenshot vergrößern'],'aria-label')
register(dialog,['Enlarged screenshot','Vergrößerter Screenshot'],'aria-label')
let current=0
function showView(i){
 current=i
 const lang=document.documentElement.lang
 const [label,alt,caption]=galleries[lang][i]
 picks.forEach((el,j)=>{
  el.textContent=galleries[lang][j][0]
  el.setAttribute('aria-pressed',String(i===j))
 })
 photo.src=(lang==='fr'?'':lang+'/')+views[i][0]+'.png?v=3'
 photo.alt=alt
 $('#caption').textContent=caption
 $('#screen').textContent=label
}
picks.forEach((b,i)=>b.onclick=()=>showView(i))
const language=$('#language')
function applyLanguage(locale){
 const code=locale.toLowerCase().split(/[-_]/)[0]
 const lang=['fr','de','en'].includes(code)?code:'en'
 document.documentElement.lang=language.value=lang
 changes.forEach(update=>update(lang))
 showView(current)
}
let preferred=navigator.languages?.[0]||navigator.language||'en'
try{preferred=sessionStorage.getItem('lalaweave.lang')||preferred}catch{}
applyLanguage(preferred)
language.onchange=()=>{
 applyLanguage(language.value)
 try{sessionStorage.setItem('lalaweave.lang',language.value)}catch{}
}
$('#zoom').onclick=$('#photo').onclick=()=>{const im=$('dialog img');im.src=photo.src;im.alt=photo.alt;dialog.showModal()}
$('#close').onclick=()=>dialog.close()
dialog.onclick=e=>{if(e.target===dialog)dialog.close()}
const threads=$('#threads')
for(const flip of [false,true]){
 let path=''
 for(let i=0;i<22;i++){
 path+='<path d="M-40 '+(80+i*7)+' C150 '+(470-i*12)+' 245 '+(80+i*3)+' 402 '+(182+i*6)+'" stroke="'+(flip?'#87ead8':'#b08cf7')+'" opacity=".34" fill="none"/>'
 }
 threads.insertAdjacentHTML('beforeend','<g transform="'+(flip?'translate(1440 485) rotate(180)':'')+'">'+path+'</g>')
}
