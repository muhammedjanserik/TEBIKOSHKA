let state,t,authRegister=false,drag=null;
const $=s=>document.querySelector(s),esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),P={APF:['Үкімет','Оппозиция'],BPF:['Ашушы үкімет','Ашушы оппозиция','Жабушы үкімет','Жабушы оппозиция']};
P.LD=['Бірінші спикер','Екінші спикер'];
function notice(s){$('#notice').textContent=s;$('#notice').style.display='block';setTimeout(()=>$('#notice').style.display='none',6000)}
const SETUP_API_VERSION=6;
async function api(action,data={}){if(['settings','setup_back','finish_registration','start','team','finish_authorize','finish_export','finish','setup_navigate'].includes(action)&&state?.setup_api_version!==SETUP_API_VERSION)throw Error('Сервердің баптау нұсқасы ескірген. Серверді қазіргі app.py кодымен қайта іске қосып, бетті жаңартыңыз.');if(playoffContext&&['draft','confirm','result','next','random_results','team','import_teams'].includes(action)){
 data={...data,section:playoffContext.key};action='po_'+(action==='import_teams'?'import':action)
}const r=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...data,revision:t?.revision})});const v=await r.json();if(!r.ok)throw Error(v.error);return v}
async function act(action,data={}){try{await api(action,data);if(action==='logout'){authRegister=false;activePlayoffTab=null;}await load()}catch(e){notice(e.message)}}
async function load(){const r=await fetch('/api/state');if(r.status===401){t=null;auth();return}state=await r.json();t=state.tournament;render()}
function teamName(id){const x=t.teams.find(x=>x.id===id);if(!x)return '';const club=(x.club||'').trim(),emoji=club?t.club_emojis?.[club]:'';return esc((emoji?emoji+' ':'')+x.name)}
function roundBadge(cell){
 if(!cell)return '—';
 if(t.format==='APF'){
  const win=cell.rank===1,label=cell.bye?'Автожеңіс':win?'Жеңіс':'Жеңіліс';
  return `<span class="apf-result"><span class="outcome-circle ${win?'win':'loss'}" role="img" aria-label="${label}" title="${label}">${win?'✓':'×'}</span><span class="round-score">${esc(cell.score)}</span></span>`
 }
 const up=cell.rank<=2,double=cell.rank===1||cell.rank===4;
 const path=up?'<path d="m3 12 5-5 5 5"/>':'<path d="m3 7 5 5 5-5"/>';
 const extra=double?(up?'<path d="m3 6 5-5 5 5"/>':'<path d="m3 13 5 5 5-5"/>'):'';
 return `<span class="bpf-result rank-${cell.rank}"><span class="rank-line"><svg class="rank-direction" viewBox="0 0 16 20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round">${path}${extra}</svg><span aria-label="${cell.rank}-ранг">${cell.rank}</span></span><span class="round-score">${esc(cell.score)}</span></span>`
}
function input(name,label,value='',type='text'){return `<label>${label}<input name="${name}" type="${type}" value="${esc(value)}" autocomplete="${name==='login'?'username':type==='password'?(authRegister?'new-password':'current-password'):'off'}" required></label>`}
function auth(){ $('#app').innerHTML=`<main class="auth"><div class="eyebrow">Дебат турнирін басқару</div><section class="panel"><h1 class="brand auth-brand"><img src="/cat-icon.svg" alt="" width="42" height="42">Tebikoshka</h1><h2>${authRegister?'Аккаунт ашу':'Кіру'}</h2><p>Турниріңіз бен нәтижелеріңіз бір жерде.</p><form id="auth">${input('login','Логин')}${input('password','Пароль','','password')}<small>Пароль кемінде 6 таңбадан тұрады.</small><p><button>${authRegister?'Аккаунт ашу':'Кіру'}</button></p></form><a id="toggle">${authRegister?'Кіру бетіне оралу':'Аккаунт ашу'}</a></section><footer>Tebikoshka · Дебат турнирін басқару</footer></main>`;$('#toggle').onclick=()=>{authRegister=!authRegister;auth()};$('#auth').onsubmit=async e=>{e.preventDefault();try{await api(authRegister?'register':'login',Object.fromEntries(new FormData(e.target)));await load()}catch(e){notice(e.message)}}}
function shell(body){$('#app').innerHTML=`<header><strong class="brand"><img src="/cat-icon.svg" alt="" width="38" height="38">Tebikoshka</strong><span>${esc(t?.name||'Жаңа турнир')}</span><small>${esc(state.login)}</small><button class="secondary" id="logout">Шығу</button></header><main>${body}<footer>Tebikoshka · АПФ және БПФ турнирлеріне арналған жұмыс кеңістігі</footer></main>`;$('#logout').onclick=()=>act('logout')}
function render(){t=state.tournament;playoffContext=null;if(!t){shell('<section class="panel welcome"><div class="welcome-copy"><div class="eyebrow">Сөзге кезек беріңіз</div><h1>Жаңа турнир</h1><p>Фракцияларды тіркеп, жеребені құрып,<br class="desktop-break"> нәтижелерді бір жерде сақтаңыз.</p><label>Өткізу түрі <select id="tournament-mode"><option value="qualification">Іріктеу</option><option value="playoff">Плей-офф</option></select></label><button id="create">Турнир жасау <span aria-hidden="true">↗</span></button><div class="welcome-note">АПФ және БПФ · Алғашқы раундқа бірге</div></div><img class="welcome-cat" src="/debate-cat.svg" alt="Күлгін сызықпен салынған, мінберде сөйлеп тұрған әзілқой мысық" width="460" height="360"></section>');$('#create').onclick=()=>act('create',{mode:$('#tournament-mode').value});return}if(t.postseason){renderPlayoff();return}if(t.status==='setup')setup();else if(t.status==='results')results();else round()}
const steps=['Баптаулар','Тіркеу','Турнирді бастау'];
let registrationTab=sessionStorage.getItem('registrationTab')||'teams';
function settingsFields(locked=false){
 return input('name','Турнир атауы',t.name)+`<label>Формат<select name="format" ${locked?'disabled':''}><option value="APF" ${t.format==='APF'?'selected':''}>АПФ</option><option value="BPF" ${t.format==='BPF'?'selected':''}>БПФ</option></select></label>${input('count','Іріктеу раундтарының саны',t.count,'number')}${input('score_min','Минимум балл',t.score_min??0,'number')}${input('score_max','Максимум балл',t.score_max??100,'number')}<small>Әр спикердің балы осы аралықта болуы керек. Минимум максимумнан аспауы тиіс.</small><label>High/Low<select name="high"><option value="none">Қолданбау</option><option value="previous">Тек алдыңғы раунд</option><option value="all">Барлық алдыңғы раундтар</option></select></label><div id="highRounds"></div><p>Бірінші раундқа High/Low қолданылмайды. «Тек алдыңғы раунд» режимінде ешбір раунд таңдалмаса, ереже қолданылмайды.</p>`
}
function bindSettings(){
  const low=$('[name=score_min]'),upper=$('[name=score_max]');for(const x of [low,upper]){x.min=0;x.step='any'}const checkLimits=()=>{upper.setCustomValidity(Number(low.value)>Number(upper.value)?'Максимум балл минимум баллдан кем болмауы керек.':'')};low.oninput=checkLimits;upper.oninput=checkLimits;checkLimits();
  const count=$('[name=count]'),high=$('[name=high]');count.min=1;count.max=30;high.value=t.high;
  let selected=new Set(t.high_rounds||[]);
  const rounds=()=>{document.querySelectorAll('[name=high_rounds]').forEach(x=>{if(x.checked)selected.add(Number(x.value));else selected.delete(Number(x.value))});const n=Math.min(30,Math.max(1,Number(count.value)||1));selected=new Set([...selected].filter(x=>x<=n));$('#highRounds').innerHTML='<p>Алдыңғы раунд режимі қолданылатын раундтар:</p>'+Array.from({length:n-1},(_,i)=>`<label><input name="high_rounds" type="checkbox" value="${i+2}" ${selected.has(i+2)?'checked':''}>${i+2}-раунд</label>`).join('');$('#highRounds').hidden=high.value!=='previous'};
  count.oninput=rounds;high.onchange=()=>$('#highRounds').hidden=high.value!=='previous';rounds();
}
function settingsData(form){
 const f=new FormData(form);
 return {...Object.fromEntries(f),format:f.get('format')||t.format,count:Number(f.get('count')),
  score_min:Number(f.get('score_min')),score_max:Number(f.get('score_max')),
  high_rounds:f.get('high')==='previous'?f.getAll('high_rounds').map(Number):[]};
}
function qualificationSteps(stage,live=false){
 const labels=live?[...steps.slice(0,2),'Ағымдағы раунд']:steps;
 return `<nav class="steps" aria-label="Турнир бөлімдері">${labels.map((label,i)=>
  `<button type="button" class="step ${i===stage?'active':''}" aria-current="${i===stage?'step':'false'}"
    onclick="${live?'liveSection':'setupSection'}(${i})">${i+1}. ${label}</button>`).join('')}</nav>`;
}
function qualificationNav(){
 if(!state.qualification?.edit||playoffContext)return '';
 const draw=t.status==='active'&&(!t.rounds.at(-1).confirmed||t.rounds.at(-1).editing);
 return qualificationSteps(2,true)+(draw?'':'<div class="playoff-actions"><button class="secondary" onclick="judgeModal()">Төреші қосу</button>'+judgeImportButton()+'</div>');
}
function liveSection(section){
 const form=$('dialog[open] #live-settings');
 if(section===0&&form)return;
 if(form&&!confirmSettingsExit(form))return;
 if(section===0)activeSettings();
 if(section===1)modal(`<h2>Тіркеу · Фракциялар</h2>${qualificationSteps(1,true)}${teamList(false)}`);
 if(section===2){$('dialog[open]')?.close();round()}
}
function confirmSettingsExit(form){
 return form.dataset.initial===JSON.stringify(settingsData(form))||
  confirm('Баптаулар сақталмады. Өзгерістерден бас тартасыз ба?');
}
async function setupSection(section){
 const form=$('#setup');
 if(!form||Number(form.dataset.stage)===section)return;
 if(form.dataset.stage==='0'&&!confirmSettingsExit(form))return;
 const data={stage:['settings','registration','start'][section]};
 const bye=form.elements.allow_bye;
 if(bye)data.allow_bye=bye.checked;
 await act('setup_navigate',data);
}
function activeSettings(){
 modal(`<h2>Баптаулар</h2>${qualificationSteps(0,true)}<form id="live-settings">${settingsFields(true)}<p id="settings-error" class="form-error" role="alert"></p><button>Сақтау</button></form>`);
 bindSettings();
 const form=$('#live-settings'),dialog=$('dialog');
 form.dataset.initial=JSON.stringify(settingsData(form));
 dialog.oncancel=e=>{if(!confirmSettingsExit(form))e.preventDefault()};
 dialog.querySelector(':scope > button').onclick=()=>liveSection(2);
 form.onsubmit=async e=>{
  e.preventDefault();
  const d=settingsData(e.target),minimum=state.qualification.minimum_count;
  if(d.count<minimum){$('#settings-error').textContent=`${minimum}-раундта сақталған нәтиже бар. Оны алып тастауға болмайды.`;return}
  if(d.count<t.rounds.length){
   const removed=t.rounds.slice(d.count).map(r=>r.number+'-раунд').join(', ');
   if(!confirm(`${removed}: жеребе, кабинет нөмірлері және төреші тағайындаулары жойылады. Растайсыз ба?`))return;
   d.remove_draw=true;
  }
  try{
   const result=await api('settings',d);
   $('dialog').close();
   await load();
   if(result.outside_scores)notice('Бұрын сақталған кей балдар жаңа аралықтан тыс қалды. Балдар сақталды.');
  }catch(e){$('#settings-error').textContent=e.message}
 };
}
function teamList(canChange){
 return `<div class="teamlist">${t.teams.map(x=>`<div class="card"><b>${teamName(x.id)}</b><small>${esc(x.club)} · ${x.speakers.map(esc).join(', ')}</small><button type="button" class="secondary" onclick="teamModal(${x.id})">Өңдеу</button>${canChange?`<button type="button" class="danger" onclick="deleteTeam(${x.id})">Жою</button>`:''}</div>`).join('')}</div>${canChange?'<button type="button" onclick="teamModal()">Фракция қосу</button><button type="button" class="secondary" onclick="importTeams()">Мәтіннен импорттау</button>':''}`;
}
function setup(){
 const stage=t.setup_stage||(t.step===5?'start':t.step>=2?'registration':'settings'),s={settings:0,registration:1,start:2}[stage];
 let body='';
 if(s===0)body=settingsFields();
 if(s===1)body=`<div role="tablist" aria-label="Тіркеу"><button type="button" role="tab" id="teams-tab" aria-controls="registration-panel" aria-selected="${registrationTab==='teams'}">Фракциялар</button><button type="button" role="tab" id="judges-tab" aria-controls="registration-panel" aria-selected="${registrationTab==='judges'}">Төрешілер</button></div><section id="registration-panel" role="tabpanel" aria-labelledby="${registrationTab}-tab">${registrationTab==='teams'?`<h2>Фракциялар</h2>${teamList(true)}`:`<h2>Төрешілер</h2>${judgeList()}<button type="button" onclick="judgeModal()">Төреші қосу</button>${judgeImportButton()}`}</section>${t.format==='APF'&&t.teams.length%2?`<div class="warning"><label><input type="checkbox" name="allow_bye" ${t.allow_bye?'checked':''}>Тақ құраммен жалғастыру: әр раундта бір автожеңіс</label></div>`:''}<div id="registration-summary" aria-live="polite"></div>`;
 if(s===2){
  const cards=[['Формат',t.format==='APF'?'АПФ':'БПФ'],['Іріктеу раундтары',t.count],['Фракциялар',t.teams.length],['Төрешілер',t.judges.length],['Бір уақытта өтетін ойындар',min()]];
  const high={none:'Қолданылмайды',all:'Барлық алдыңғы раундтар',previous:`Тек алдыңғы раунд (${(t.high_rounds||[]).join(', ')}-раундтар)`}[t.high];
  body=`<h2>${esc(t.name)}</h2><div class="ready-grid">${cards.map(([label,value])=>`<div class="card"><small>${label}</small><b>${value}</b></div>`).join('')}</div>
   <p>Спикер балдары <b>${esc(t.score_min??0)}–${esc(t.score_max??'шектеусіз')}</b></p><p>High/Low <b>${esc(high)}</b></p>`;
 }
 shell(`<div class="eyebrow">Турнирді баптау</div><h1>${steps[s]}</h1>${qualificationSteps(s)}<form id="setup" data-stage="${s}" class="panel">${body}<nav>${s?'<button type="button" class="secondary" id="back">Артқа</button>':'<span></span>'}<button id="setup-next">${[t.return_to_start?'Сақтау':'Сақтау және тіркеуге өту','Тіркеуді аяқтау','Бірінші раундты бастау'][s]}</button></nav></form>`);
 if(s===0){bindSettings();$('#setup').dataset.initial=JSON.stringify(settingsData($('#setup')))}
 if(s===1){
  for(const tab of ['teams','judges'])$('#'+tab+'-tab').onclick=()=>{if($('[name=allow_bye]'))t.allow_bye=$('[name=allow_bye]').checked;registrationTab=tab;sessionStorage.setItem('registrationTab',tab);setup()};
  const check=()=>{const n=t.teams.length,bpf=t.format==='BPF',missingTeams=bpf?(n<4?4-n:(4-n%4)%4):Math.max(0,2-n),rooms=bpf?Math.max(1,Math.ceil(n/4)):Math.floor(n/2),missingJudges=Math.max(0,rooms-t.judges.length),bye=n%2&&!bpf&&!$('[name=allow_bye]')?.checked;$('#registration-summary').innerHTML=`<p>Тіркелгені: <b>${n}</b> фракция · <b>${t.judges.length}</b> төреші · ${rooms} рум</p>${missingTeams?`<p class="warning">Тағы ${missingTeams} фракция қажет</p>`:''}${missingJudges?`<p class="warning">Тағы ${missingJudges} төреші қажет</p>`:''}${bye?'<p class="warning">Автожеңісті растаңыз</p>':''}`;$('#setup-next').disabled=!!(missingTeams||missingJudges||bye)};
  if($('[name=allow_bye]'))$('[name=allow_bye]').onchange=check;check();
 }
 if($('#back'))$('#back').onclick=()=>setupSection(s-1);
 $('#setup').onsubmit=e=>{e.preventDefault();const d=s===0?settingsData(e.target):{allow_bye:new FormData(e.target).has('allow_bye')};act(['settings','finish_registration','start'][s],d)}
}
async function deleteTeam(id){const x=team(id);if(!x||!confirm(`«${x.name}» фракциясын жоюды растайсыз ба?`))return;await act('delete_team',{id})}
function min(){
 const p=state.tournament?.postseason;
 if(!p)return Math.floor(t.teams.length/P[t.format].length);
 return Math.max(0,...Object.values(p.sections).filter(s=>s.champion===null)
  .map(s=>s.rounds.at(-1)?.rooms.length??s.count/(s.format==='BPF'?4:2)));
}
function judgeList(){return `<p>Қажетті минимум: <b>${min()}</b> · Тіркелгені: <b>${t.judges.length}</b></p>${t.judges.map(j=>`<div class="row"><span>${esc(j.name)}</span><div><button type="button" class="secondary" onclick="judgeModal(${j.id})">Өңдеу</button><button type="button" class="danger" onclick="act('delete_judge',{id:${j.id}})">Төрешіні жою</button></div></div>`).join('')}`}
function modal(html){document.querySelector('dialog')?.remove();document.body.insertAdjacentHTML('beforeend',`<dialog>${html}<button type="button" class="secondary" onclick="this.closest('dialog').close()">Жабу</button></dialog>`);$('dialog').showModal()}
function teamModal(id){const ld=playoffContext?.key==='ld';let x=t.teams.find(x=>x.id===id);modal(`<h2>${ld?(id?'Спикерді өңдеу':'Спикер қосу'):(id?'Фракцияны өңдеу':'Фракция қосу')}</h2><form id="team" autocomplete="off">${input('name',ld?'Аты-жөні':'Фракция атауы',x?.name)}<div class="club-field">${input('club','Клуб',x?.club)}<div id="club-options" class="club-suggestions" role="listbox" aria-label="Клуб ұсыныстары" hidden></div></div>${ld?'':input('speaker1','Бірінші спикер',x?.speakers[0])+input('speaker2','Екінші спикер',x?.speakers[1])}<label>Клэш (міндетті емес)<input name="clashes" value="${esc(x?.clashes||'')}" autocomplete="off" aria-describedby="clash-help"></label><small id="clash-help">Клэш бар төрешілердің аты-жөнін үтірмен бөліп жазыңыз</small><button>Сақтау</button></form>`);clubSuggestions();$('#team').onsubmit=async e=>{e.preventDefault();try{await api('team',{...Object.fromEntries(new FormData(e.target)),id});$('dialog').close();load()}catch(e){notice(e.message)}}}
function clubSuggestions(){
 const field=$('#team [name=club]'),list=$('#club-options'),wrap=field.closest('.club-field'),clubs=[...new Set(t.teams.map(x=>(x.club||'').trim()).filter(Boolean))];
 field.required=false;field.autocomplete='off';field.removeAttribute('list');field.setAttribute('aria-controls','club-options');field.setAttribute('aria-autocomplete','list');
 const close=()=>{list.hidden=true;field.setAttribute('aria-expanded','false')};
 const show=()=>{const query=field.value.trim().toLocaleLowerCase();list.innerHTML=clubs.filter(c=>c.toLocaleLowerCase().includes(query)).map(c=>`<button type="button" role="option">${esc(c)}</button>`).join('');list.hidden=!list.children.length;field.setAttribute('aria-expanded',String(!list.hidden));[...list.children].forEach((b,i)=>{b.onclick=()=>{field.value=b.textContent;field.focus();close()};b.onkeydown=e=>{if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();const next=list.children[i+(e.key==='ArrowDown'?1:-1)];(next||field).focus()}if(e.key==='Escape'){field.focus();close()}}})};
 field.onfocus=show;field.oninput=show;field.onkeydown=e=>{if(e.key==='ArrowDown'){e.preventDefault();show();list.firstElementChild?.focus()}if(e.key==='Escape')close()};wrap.addEventListener('focusout',()=>setTimeout(()=>{if(!wrap.contains(document.activeElement))close()},0));close()
}
function judgeImportButton(){
 return '<button type="button" class="secondary" onclick="judgeImport()">Мәтін арқылы тіркеу</button>';
}
function judgeModal(id){
 const j=t.judges.find(j=>j.id===id);
 modal(`<h2>Төреші</h2><form id="judge">${input('name','Аты-жөні',j?.name)}
 <label>Клэш бар фракциялар<input name="clashes" value="${esc(j?.team_clashes?.map(x=>x.name).join(', '))}"></label>
 <small>Фракция атауларын үтірмен бөліп жазыңыз.</small><p class="form-error" role="alert"></p><button>Сақтау</button>${judgeImportButton()}</form>`);
 $('#judge').onsubmit=async e=>{
  e.preventDefault();
  try{await api('judge',{id,...Object.fromEntries(new FormData(e.target))});$('dialog').close();await load()}
  catch(error){e.target.querySelector('.form-error').textContent=error.message}
 };
}
function judgeImport(){
 modal(`<h2>Мәтін арқылы тіркеу</h2><form id="judge-import">
 <label>Әр жолға бір төреші<textarea name="text" rows="8" required aria-describedby="judge-import-help" placeholder="Абай Сәрсен | Кратос, Феномен&#10;Аружан&#10;Бекжан Әли | Қайдан табам"></textarea></label>
 <p id="judge-import-help">Клэш бар фракцияларды | белгісінен кейін үтірмен бөліңіз.</p>
 <div id="judge-preview" aria-live="polite"></div><p class="form-error" role="alert"></p>
 <div class="judge-import-actions"><button type="submit" id="save-judges" disabled>Тіркеу</button></div></form>`);
 const dialog=$('dialog'),form=$('#judge-import'),field=form.elements.text,save=$('#save-judges');
 const close=dialog.querySelector(':scope > button'),preview=$('#judge-preview'),error=form.querySelector('.form-error');
 dialog.classList.add('import-dialog','judge-import-dialog');
 save.before(close);
 let version=0,timer,saving=false,validText=null;
 dialog.oncancel=e=>{if(saving)e.preventDefault()};
 dialog.onclose=()=>{clearTimeout(timer);version++};
 field.oninput=()=>{
  const request=++version,text=field.value;
  clearTimeout(timer);
  validText=null;
  save.disabled=true;
  error.textContent='';
  preview.textContent='';
  if(!text.trim())return;
  timer=setTimeout(async()=>{
   try{
    const data=await api('judge_preview',{text});
    if(request!==version||text!==field.value)return;
    error.textContent=data.errors.join(' · ');
    const rows=data.rows.map(row=>{
     const clashes=row.team_clashes.map(x=>esc(x.name)+(x.ambiguous?' (бірнеше фракция сәйкес)':!x.ids.length?' (фракция табылмады)':'')).join(', ');
     return `<tr><td>${esc(row.name)}</td><td>${clashes||'—'}</td><td>${esc(row.status||'Дайын')}</td></tr>`;
    });
    preview.innerHTML=`<p>Жаңа төрешілер: <b>${data.count}</b> · Қайталанған: ${rows.length-data.count} · Қате: ${data.errors.length}</p>
     ${rows.length?`<div class="scroll"><table><thead><tr><th>Төреші</th><th>Клэш</th><th>Тексеру</th></tr></thead><tbody>${rows.join('')}</tbody></table></div>`:''}`;
    if(data.count&&!data.errors.length){validText=text;save.disabled=false}
   }catch(e){if(request===version)error.textContent=e.message}
  },80);
 };
 form.onsubmit=async e=>{
  e.preventDefault();
  if(saving)return;
  const text=field.value;
  if(text!==validText){field.oninput();return}
  saving=field.disabled=save.disabled=close.disabled=true;
  error.textContent='';
  try{await api('import_judges',{text})}
  catch(e){
   error.textContent=e.message;
   saving=field.disabled=save.disabled=close.disabled=false;
   return;
  }
  dialog.close();
  try{await load()}catch(e){notice('Төрешілер сақталды. Тізімді көру үшін бетті жаңартыңыз.')}
 };
}
const team=id=>t.teams.find(x=>x.id===id),judge=id=>t.judges.find(x=>x.id===id)?.name||t.rounds.at(-1)?.judge_names?.[id]||'Төреші';
// Match full names at assignment time, including judges registered after teams.
const normalizedClashName=name=>String(name??'').normalize('NFC').trim().replace(/\s+/gu,' ').toLowerCase();
function clashPairs(room){
 if(!room)return [];
 return room.teams.flatMap(id=>{const x=team(id),names=new Set((x.clashes||'').split(',').map(normalizedClashName).filter(Boolean));return room.judges.filter(jid=>names.has(normalizedClashName(judge(jid)))||t.judges.find(j=>j.id===jid)?.team_clashes?.some(entry=>entry.ids.includes(x.faction_id??(t.format==='LD'?null:id))||((entry.ambiguous||!entry.ids.length)&&normalizedClashName(entry.name)===normalizedClashName(x.faction_name??(t.format==='LD'?'':x.name))))).map(jid=>({team:id,judge:jid,label:`Клэш · ${judge(jid)} — ${x.name}`}))})
}
function clashBadge(room,kind,id){
 const labels=clashPairs(room).filter(pair=>pair[kind]===id).map(pair=>pair.label);
 return labels.length?`<button type="button" class="clash-badge" draggable="false" title="${esc(labels.join('\n'))}" aria-label="${esc(labels.join('; '))}" onclick="event.stopPropagation();showClash(this)" ondragstart="event.preventDefault();event.stopPropagation()">!</button>`:''
}
function showClash(button){modal('<h2>Клэш</h2>'+button.title.split('\n').map(label=>'<p>'+esc(label)+'</p>').join(''))}
function roundSpeakers(team,number){
 return team.speakers.map((name,i)=>team.roster?.[i].findLast(person=>person.from<=number)?.name??name);
}
function roomLocked(i){return !playoffContext && !!t.rounds.at(-1).results[i]}
function teamCard(id,ri,pi){const x=team(id),speakers=roundSpeakers(x,t.rounds.at(-1).number);return `<div class="card" data-participant="${id}" draggable="${!roomLocked(ri)}" ondragend="drag=null" ondragstart='drag={type:"team",ri:${ri},pi:${pi}}'><b>${teamName(x.id)}</b><span data-clash-team="${id}">${clashBadge(t.rounds.at(-1).rooms[ri],'team',id)}</span><small>${esc(x.club)}</small>${speakers.length?`<small>${speakers.map(esc).join(', ')}</small>`:''}</div>`}
function judgeCard(id,assigned=true,ri=-1){return `<div class="card" draggable="true" ondragstart='drag={type:"judge",id:${id}}'><span>${esc(judge(id))}</span>${assigned?`<span data-clash-judge="${id}">${clashBadge(t.rounds.at(-1).rooms[ri],'judge',id)}</span><button type="button" class="secondary" onclick="moveJudge(${id},-1)">Босату</button>`:''}</div>`}
function warnings(){let r=t.rounds.at(-1),msgs=new Set();for(let old of t.rounds.slice(0,-1)){if(!old.confirmed)continue;for(let room of r.rooms){room.teams.forEach((id,p)=>{if(old.rooms.some(o=>o.teams[p]===id))msgs.add('Кейбір фракциялар осы позицияда бұрын ойнаған.')});for(let a=0;a<room.teams.length;a++)for(let b=a+1;b<room.teams.length;b++)if(old.rooms.some(o=>o.teams.includes(room.teams[a])&&o.teams.includes(room.teams[b])))msgs.add('Бұрын кездескен фракциялар бір румға түсті.')}}return [...msgs].map(esc).join(' ')}
function roomJudges(r,i){
 return r.rooms[i].judges.map(id=>esc(r.judge_names?.[id]||judge(id))).join(', ');
}
function historyPicker(selected=0){
 if(playoffContext)return '';
 const rounds=t.rounds.filter(r=>r.confirmed&&!r.editing&&(r!==t.rounds.at(-1)||t.status==='results'||t.qualification_summary_pending));
 return rounds.length?`<select class="past-round" aria-label="Іріктеу раундын таңдау" onchange="if(this.value)pastRound(Number(this.value))">
 <option value="">Өткен раундтар</option>${rounds.map(r=>`<option value="${r.number}" ${r.number===selected?'selected':''}>${r.number}-раунд</option>`).join('')}</select>`:'';
}
function pastRound(number){
 const r=t.rounds[number-1];
 shell(`<div class="playoff-actions">${historyPicker(number)}<button class="secondary" onclick="results(t.status==='active')">Рейтинг</button>
 ${t.status==='active'?'<button class="secondary" onclick="round()">Раундқа оралу</button>':''}</div>
 <h1>${number}-раунд · Нәтижелер</h1>${resultTable(r,P[t.format],true)}`);
}
function motionBalance(r,size){
 const points=Array(size).fill(0);
 let count=0;
 r.rooms.forEach(({teams},i)=>{
  const group=r.results[i];
  if(!group||teams.length!==size||new Set(teams).size!==size||Object.keys(group).length!==size)return;
  const entries=teams.map(id=>group[id]);
  if(!entries.every(v=>Number.isInteger(v?.rank)&&v.rank>=1&&v.rank<=size&&
     Array.isArray(v.scores)&&v.scores.length===2&&v.scores.every(x=>Number.isFinite(x)&&x>=0)))return;
  if(new Set(entries.map(v=>v.rank)).size!==size)return;
  entries.forEach((v,j)=>points[j]+=size-v.rank);
  count++;
 });
 return {count,points};
}
function balanceModal(){
 const labels=t.format==='BPF'?['АҮ','АО','ЖҮ','ЖО']:P.APF;
 const rows=t.rounds.map(r=>{
  const {count,points}=motionBalance(r,labels.length);
  return `<tr><th scope="row">${r.number}-раунд${count<r.rooms.length?'<br><small>Аяқталмаған</small>':''}</th>
   <td>${count}/${r.rooms.length}</td>${count?points.map(x=>`<td>${x}</td>`).join(''):`<td colspan="${labels.length}">Есеп жоқ</td>`}</tr>`;
 }).join('');
 modal(`<h2 id="balance-title">Қарар балансы</h2>
 <div class="balance-scroll" tabindex="0"><table><thead><tr><th>Раунд</th><th>Есептелген ойындар</th>${labels.map(x=>`<th>${x}</th>`).join('')}</tr></thead>
 <tbody>${rows}</tbody></table></div>
 <p>Бұл көрсеткіш позициялар жинаған командалық ұпайларды көрсетеді. Оған командалардың күші мен төрешілік те әсер етеді.</p>`);
 $('dialog').setAttribute('aria-labelledby','balance-title');
}
function resultTable(r,positions,past=false){
 const labels=['Кабинет',...positions,'Төрешілер','Нәтиже'];
 const keys=r.public_order??r.rooms.map((_,i)=>i);
 const games=r.bye!==null?[...keys,'bye']:keys;
 const rows=games.map(i=>{
  const bye=i==='bye',room=r.rooms[i],action=r.results[i]?'<span class="badge">Нәтиже сақталды</span>':'Енгізу →';
  const cells=bye?['Автожеңіс',teamName(r.bye)+' · Жеңіс',...positions.slice(1).map(()=>''),'—',action]:
    [esc(room.cabinet),...room.teams.map(teamName),roomJudges(r,i),action];
  return `<tr class="clickable" tabindex="0" role="button" onclick="resultModal('${i}',${past?r.number:0})" onkeydown="if(event.key==='Enter')resultModal('${i}',${past?r.number:0})">
   ${cells.map((v,k)=>`<td data-label="${labels[k]}">${v}</td>`).join('')}</tr>`;
 }).join('');
 return `<div class="result-tools"><p>Нәтиже енгізу үшін рум жолын басыңыз.</p>
  ${past?'':`<button id="edit-draw"  class="secondary" onclick="act('edit_draw',{number:${r.number}})">Жеребені өңдеу</button>`}</div>
  <div class="panel game-list"><table><thead><tr>${labels.map(p=>`<th>${p}</th>`).join('')}</tr></thead>
  <tbody>${rows}</tbody></table></div>`;
}
function round(){const section=playoffContext?.section;const r=t.rounds.at(-1),done=Object.keys(r.results).length===r.rooms.length+(r.bye!==null),positions=P[t.format];if(section&&r.confirmed){playoffResults(section,r,done);return}
if(t.qualification_summary_pending&&!section){
 shell(`<h1>Іріктеу раундтары аяқталды</h1>${qualificationNav()}${historyPicker()}<button onclick="act('next',{number:${r.number}})">Іріктеу нәтижелерін шығару</button>`);
 return;
}
let body='';
if(!r.confirmed||r.editing){let assigned=r.rooms.flatMap(x=>x.judges);body=`<p>Қатысушыларды позициялар арасында сүйреңіз. Бос төрешілерді румға апарыңыз.</p><div id="warnings" class="warning" ${warnings()?'':'hidden'}>${warnings()}</div><div class="draw-layout"><div class="panel rooms-panel">${r.rooms.map((room,ri)=>`<div class="room"><label>${roomLocked(ri)?'<small>Құрам бекітілген</small>':''}Кабинет<input name="cabinet${ri}" autocomplete="off" value="${esc(room.cabinet)}" onchange="t.rounds.at(-1).rooms[${ri}].cabinet=this.value;saveCabinet()"></label><div class="slots">${room.teams.map((id,pi)=>`<div class="slot" ondragover="event.preventDefault()" ondrop="event.preventDefault();dropTeam(${ri},${pi})"><small>${positions[pi]}</small>${teamCard(id,ri,pi)}</div>`).join('')}</div><div class="judgezone" data-room="${ri}" ondragover="event.preventDefault()" ondrop="dropJudge(${ri})"><small>Төрешілер</small>${room.judges.map(id=>judgeCard(id,true,ri)).join('')}${room.judges.length?'':`<button type="button" class="secondary assign-judge" onclick="assignJudgeModal(${ri})">Төреші таңдау</button>`}</div></div>`).join('')}${r.bye!==null?`<div class="panel">Автожеңіс: <b>${teamName(r.bye)}</b> · ${roundSpeakers(team(r.bye),r.number).map(esc).join(', ')}</div>`:''}</div><aside class="panel judges-sidebar"><h2>Бос төрешілер</h2><div class="judgezone free-judges" ondragover="event.preventDefault()" ondrop="dropJudge(-1)">${t.judges.filter(j=>!assigned.includes(j.id)).map(j=>judgeCard(j.id,false)).join('')||'<p>Барлық төреші тағайындалған.</p>'}</div><button onclick="judgeModal()">Төреші қосу</button><button class="secondary" onclick="modal(judgeList())">Төрешілерді өңдеу</button>${judgeImportButton()}</aside></div><nav>${!section&&state.qualification.redraw?'<button class="secondary" id="redraw">Жеребені қайта тастау</button>':'<span></span>'}<button id="confirm">Растау</button></nav>`;
 }else body=`${resultTable(r,positions)}<nav>${section?'':'<button class="secondary" onclick="results(true)">Ағымдағы рейтинг</button>'}<div class="round-result-actions"><button class="secondary" id="random-results">Рандом нәтижелер</button><button id="next" ${done?'':'disabled'}>${section?(r.rooms.length===1?'Жеңімпазды бекіту':'Келесі кезең →'):(r.number===t.count?'Іріктеу нәтижелерін шығару':'Келесі раунд →')}</button></div></nav>${done?'':'<p>Жалғастыру үшін барлық румның және автожеңістің нәтижелерін сақтаңыз.</p>'}`;
shell(`${section?playoffNavigation():''}<div class="eyebrow">${section?playoffLabels[playoffContext.key]:`${t.format==='APF'?'АПФ':'БПФ'} · ${r.number} / ${t.count} іріктеу раунды`}</div><h1>${section?esc(r.name):r.number+'-раунд'} ${r.confirmed&&!r.editing?'· Нәтижелер':'· Жеребе'}</h1>${qualificationNav()}${historyPicker()}${body}${section?playoffBracket(section):''}`);if($('#redraw'))$('#redraw').onclick=async()=>{
 if(!confirm('Осы раундтың жеребесі, қолмен ауыстырылған позициялар, кабинет нөмірлері және төреші тағайындаулары қайта құрылады. Растайсыз ба?'))return;
 if(cabinetSave&&!(await cabinetSave))return;
 if(!draftPending)await act('redraw',{number:r.number});
};if($('#random-results'))$('#random-results').onclick=()=>fillRandom(r.number);if($('#confirm'))$('#confirm').onclick=async()=>{if(cabinetSave&&!(await cabinetSave))return;if(!$('#confirm')||draftPending)return;act('confirm',{number:r.number,rooms:r.rooms})};if($('#next'))$('#next').onclick=()=>act('next',{number:r.number})}
let draftPending=false;
async function saveDraft(){if(draftPending)return;draftPending=true;try{await api('draft',{number:t.rounds.at(-1).number,rooms:t.rounds.at(-1).rooms});await load();return true}catch(e){notice(e.message);await load();return false}finally{draftPending=false}}
let cabinetSave=null;
function saveCabinet(){
 const current=t, r=t.rounds.at(-1), rooms=structuredClone(r.rooms), previous=cabinetSave;
 cabinetSave=(async()=>{
  if(previous&&!(await previous))return false;
  if(current!==t)return false;
  draftPending=true;
  try{
   const saved=await api('draft',{number:r.number,rooms});
   t.revision=state.tournament.revision=saved.revision;
   return true;
  }catch(error){notice(error.message);await load();return false}
  finally{draftPending=false}
 })();
 const pending=cabinetSave;
 pending.finally(()=>{if(cabinetSave===pending)cabinetSave=null});
}
function dropTeam(roomIndex, positionIndex){
 if(drag?.type!=='team'||draftPending)return;
 const {ri:sourceRoom,pi:sourcePosition}=drag;
 drag=null;
 if(sourceRoom===roomIndex&&sourcePosition===positionIndex)return;
 const rooms=t.rounds.at(-1).rooms;
 if(roomLocked(sourceRoom)||roomLocked(roomIndex))return notice('Нәтижесі бар ойынның құрамы бекітілген.');
 const source=rooms[sourceRoom].teams, target=rooms[roomIndex].teams;
 if(!playoffContext&&t.format==='BPF'&&t.rounds.length<=4&&sourcePosition!==positionIndex){
  for(const [id,p] of [[source[sourcePosition],positionIndex],[target[positionIndex],sourcePosition]]){
   if(t.rounds.slice(0,-1).some(r=>r.confirmed&&r.rooms.some(room=>room.teams[p]===id)))
    return notice(team(id).name+' «'+P.BPF[p]+'» позициясында бұрын ойнаған.');
  }
 }
 [source[sourcePosition],target[positionIndex]]=[target[positionIndex],source[sourcePosition]];
 round();
 saveDraft();
}
async function moveJudge(id,ri){if(draftPending)return false;let rooms=t.rounds.at(-1).rooms;rooms.forEach(x=>x.judges=x.judges.filter(j=>j!==id));if(ri>=0)rooms[ri].judges.push(id);round();return await saveDraft()}
function dropJudge(ri){if(drag?.type==='judge')moveJudge(drag.id,ri);drag=null}
function freeJudges(){const used=t.rounds.at(-1).rooms.flatMap(x=>x.judges);return t.judges.filter(j=>!used.includes(j.id))}
function assignJudgeModal(ri){
 modal(`<h2>Төреші тағайындау · ${esc(t.rounds.at(-1).rooms[ri].cabinet)}</h2><div class="judge-picker">${freeJudges().map(j=>`<button class="secondary" data-judge="${j.id}">${esc(j.name)}</button>`).join('')||'<p>Бос төреші жоқ. Басқа румнан төрешіні босатыңыз.</p>'}</div><p class="form-error" role="alert"></p>`);
 document.querySelectorAll('[data-judge]').forEach(b=>b.onclick=async()=>{document.querySelectorAll('[data-judge]').forEach(x=>x.disabled=true);if(await moveJudge(Number(b.dataset.judge),ri))$('dialog').close();else{$('dialog .form-error').textContent='Тағайындау сақталмады. Терезені қайта ашып, қайталаңыз.'}})
}
const scoreDisplay=new Intl.NumberFormat('en-US',{maximumFractionDigits:2,useGrouping:false});
function parseScore(value){
 const text=value.trim();
 const match=/^(\d+)(?:[.,](\d{1,2}))?$/.exec(text);
 if(!match)return null;
 return BigInt(match[1])*100n+BigInt((match[2]||'').padEnd(2,'0'));
}
function resultModal(key,past=0){
 const r=past?t.rounds[past-1]:t.rounds.at(-1),number=r.number,bye=key==='bye',apf=t.format==='APF';
 const ids=bye?[r.bye]:r.rooms[Number(key)].teams,old=r.results[key]||{};
 const scoreName=(id,i)=>`score${number}_${id}_${i}`;
 const limits=past&&r.limits||t;
 const [low,high]=[limits.score_min??0,limits.score_max];
 const range=`${low}–${high??'шектеусіз'}`;
 modal(`<h2>${bye?'Автожеңіс':esc(r.rooms[Number(key)].cabinet)+' кабинеті'}</h2>${bye?'':`<p class="game-judges"><b>Төрешілер</b> · ${roomJudges(r,key)}</p>`}<p>Спикер балдары ${esc(range)}</p>${past&&t.postseason?'<p class="warning">Іріктеу рейтингі жаңарады. Плей-офф қатысушылары мен сеткасы өзгермейді.</p>':''}<form id="result"  autocomplete="off" novalidate>${!bye&&apf?`<label>Жеңімпаз<select name="winner" required><option value="">Таңдаңыз</option>${ids.map(id=>`<option value="${id}" ${old[id]?.rank===1?'selected':''}>${teamName(id)}</option>`).join('')}</select></label>`:''}<div class="result-teams">${ids.map((id,i)=>{const x=team(id),v=old[id];return `<section class="result-team"><b>${teamName(x.id)}</b><small>${bye?'Жеңіс':P[t.format][i]}</small>${!bye&&!apf?`<label>Ранг<select name="rank${id}" required><option value="">Таңдаңыз</option>${[1,2,3,4].map(n=>`<option value="${n}" ${v?.rank===n?'selected':''}>${n}</option>`).join('')}</select></label>`:''}<div class="score-fields">${roundSpeakers(x,number).map((s,j)=>`<label>${esc(s)}<input name="${scoreName(id,j)}" inputmode="decimal" required value="${v?scoreDisplay.format(v.scores[j]):''}"></label>`).join('')}</div></section>`}).join('')}</div><div class="result-actions"><p id="result-error" class="form-error" role="alert" aria-live="polite"></p><button>Сақтау</button>${bye?'':`<button type="button" id="by-score" class="secondary">${apf?'Балл бойынша жеңімпазды таңдау':'Балл бойынша ранг беру'}</button>`}<button type="button" class="secondary" onclick="this.closest('dialog').close()">Жабу</button></div></form>`);
 $('dialog').classList.add('result-dialog');$('dialog > button').remove();
 const form=$('#result'),rankSelects=[...form.querySelectorAll('select[name^=rank]')];
 const dialog=form.closest('dialog'),snapshot=()=>JSON.stringify([...new FormData(form)]),initial=snapshot();
 const discard=()=>snapshot()===initial||confirm('Сақталмаған нәтижені өшіруге келісесіз бе?');
 dialog.oncancel=e=>{if(!discard())e.preventDefault()};
 form.querySelector('.result-actions button:last-child').onclick=()=>{if(discard())dialog.close()};
 const warn=e=>{if(snapshot()!==initial){e.preventDefault();e.returnValue=''}};
 window.addEventListener('beforeunload',warn);
 dialog.addEventListener('close',()=>window.removeEventListener('beforeunload',warn),{once:true});
 const syncRanks=()=>{const selected=rankSelects.map(s=>s.value).filter(Boolean);rankSelects.forEach(s=>[...s.options].forEach(o=>o.disabled=!!o.value&&o.value!==s.value&&selected.includes(o.value)))};
 rankSelects.forEach(s=>s.onchange=syncRanks);syncRanks();
 const fields=ids.flatMap(id=>[0,1].map(i=>({input:form.elements[scoreName(id,i)],previous:old[id]?.scores[i]})));
 const error=$('#result-error');
 form.oninput=e=>{e.target.removeAttribute('aria-invalid');error.textContent=''};
 function invalid(field,message){
  field.setAttribute('aria-invalid','true');field.focus();error.textContent=message;
 }
 function checkScores(allowUnchanged=false){
  error.textContent='';
  const scores=[];
  for(const {input,previous} of fields){
   const value=input.value.trim(),cents=parseScore(value);
   if(cents===null){
    invalid(input,!value?'Әр спикердің балын енгізіңіз.':'Баллды нүктемен немесе үтірмен енгізіңіз. Ең көбі екі ондық таңба рұқсат.');
    return null;
   }
   const score=Number(value.replace(',','.'));
   const unchanged=allowUnchanged&&previous!==undefined&&cents===parseScore(scoreDisplay.format(previous));
   if(!Number.isFinite(score)||(!unchanged&&(score<low||(high!=null&&score>high)))){
    invalid(input,`Балл ${range} аралығында болуы керек.`);
    return null;
   }
   scores.push(cents);
  }
  return scores;
 }
 if(!bye)$('#by-score').onclick=()=>{
  const scores=checkScores();
  if(!scores)return;
  const sorted=ids.map((id,i)=>({id,sum:scores[i*2]+scores[i*2+1]})).sort((a,b)=>a.sum>b.sum?-1:a.sum<b.sum?1:0);
  const ties=sorted.filter((x,i)=>x.sum===sorted[i-1]?.sum||x.sum===sorted[i+1]?.sum);
  if(ties.length){error.textContent='Қосындысы тең фракциялар: '+ties.map(x=>team(x.id).name).join(', ')+'. Қолмен таңдаңыз.';return}
  if(apf)form.elements.winner.value=sorted[0].id;
  else{sorted.forEach((x,i)=>form.elements['rank'+x.id].value=i+1);syncRanks()}
 };
 form.onsubmit=async e=>{
  e.preventDefault();
  if(!checkScores(true))return;
  const missing=[...form.querySelectorAll('select')].find(x=>!x.value);
  if(missing){invalid(missing,apf?'Жеңімпазды таңдаңыз.':'Әр фракцияның рангін таңдаңыз.');return}
  const f=new FormData(form),values={};
  ids.forEach(id=>values[id]={rank:bye?1:apf?(f.get('winner')===String(id)?1:2):Number(f.get('rank'+id)),
   scores:[0,1].map(i=>f.get(scoreName(id,i)).trim())});
  const save=form.querySelector('button');save.disabled=true;
  try{await api(past?'correct_result':'result',{number:r.number,room:key,values});await load();$('dialog').close();if(past)pastRound(past)}catch(e){$('#result-error').textContent=e.message}finally{save.disabled=false}
 }
}
function results(interim=false){playoffContext=null;t=state.tournament;let [teams,speakers]=state.rankings,heads=Array.from({length:t.count},(_,i)=>`<th>${i+1}-раунд</th>`).join('');shell(`<div class="eyebrow">${esc(t.name)}</div><h1>${interim?'Ағымдағы рейтинг':'Турнир нәтижелері'}</h1>${interim?qualificationNav():''}${historyPicker()}<p>Тең ұпайлар ортақ орын алады. Брейк шегіндегі теңдік автоматты шешілмейді.</p><h2>Фракциялар рейтингі</h2><div class="panel scroll"><table><thead><tr><th>Орын</th><th>Фракция</th>${heads}<th>Командалық ұпай</th><th>Спикерлік балл</th></tr></thead><tbody>${teams.map(x=>`<tr><td>${x.place}</td><td>${teamName(x.id)}</td>${Array.from({length:t.count},(_,i)=>{let c=x.cells[i];return `<td>${roundBadge(c)}</td>`}).join('')}<td><b>${x.points}</b></td><td>${x.total}</td></tr>`).join('')}</tbody></table></div><h2>Спикерлер рейтингі</h2><div class="panel scroll"><table><thead><tr><th>Орын</th><th>Аты-жөні</th><th>Фракция</th>${heads}<th>Жалпы балл</th></tr></thead><tbody>${speakers.map(x=>`<tr><td>${x.place}</td><td>${esc(x.name)}</td><td>${teamName(x.team_id)}</td>${Array.from({length:t.count},(_,i)=>`<td>${x.cells[i]??'—'}</td>`).join('')}<td><b>${x.total}</b></td></tr>`).join('')}</tbody></table></div>${interim?'<button onclick="round()">Раундқа оралу</button>':`<div class="panel playoff-actions"><button onclick="downloadRatings()">Нәтижелерді жүктеу</button>${t.postseason?`<button class="secondary" onclick="render()">Плей-оффқа оралу</button>${Object.keys(t.postseason.sections).length&&Object.values(t.postseason.sections).every(section=>section.champion!==null)?'<button id="finish">Турнирді аяқтау</button>':''}`:'<button class="secondary" onclick="act(&quot;po_open&quot;)">Плей-офф жасау</button><button id="finish">Турнирді аяқтау</button>'}</div>`}<button class="balance-link" onclick="balanceModal()">Қарар балансы</button>`);if($('#finish'))$('#finish').onclick=finishModal}
function downloadWorkbook(file){
 const bytes=Uint8Array.from(atob(file),c=>c.charCodeAt(0));
 if(bytes[0]!==80||bytes[1]!==75)throw Error('Excel файлын алу сәтсіз болды. Қайталап көріңіз.');
 const url=URL.createObjectURL(new Blob([bytes],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}));
 const link=document.createElement('a');
 link.href=url;link.download='ratings.xlsx';link.click();
 setTimeout(()=>URL.revokeObjectURL(url),30000);
}
async function downloadRatings(){
 try{downloadWorkbook((await api('ratings_export')).file)}
 catch(error){notice(error.message)}
}
function finishModal(){
 modal(`<h2>Турнирді аяқтау</h2><form id="finish-password">
 ${input('password','Аккаунт паролі','','password')}<p class="form-error" role="alert"></p><button>Жалғастыру</button></form>`);
 const form=$('#finish-password'),dialog=$('dialog'),submit=form.querySelector('button');
 form.onsubmit=async e=>{
  e.preventDefault();
  if(submit.disabled)return;
  submit.disabled=true;
  try{
   const {token}=await api('finish_authorize',{password:form.elements.password.value});
   if(dialog.open)finishChoice(token);
  }catch(error){form.querySelector('.form-error').textContent=error.message}
  finally{submit.disabled=false}
 };
}
function finishChoice(token){
 modal(`<h2>Турнирді аяқтамас бұрын нәтижелерді жүктейсіз бе?</h2>
 <p>Екі әрекет те турнирді аяқтап, белсенді турнир деректерін жояды. “Жүктеу” нәтижелер файлын да сақтауға мүмкіндік береді.</p>
 <p class="form-error" role="alert"></p><div class="playoff-actions">
 <button type="button" data-choice="download">Жүктеу</button><button type="button" class="danger" data-choice="delete">Жою</button></div>`);
 const dialog=$('dialog'),buttons=[...dialog.querySelectorAll('button')];
 const error=dialog.querySelector('.form-error');
 let pending=false;
 dialog.oncancel=e=>{if(pending)e.preventDefault()};
 for(const button of dialog.querySelectorAll('[data-choice]'))button.onclick=async()=>{
  if(pending)return;
  pending=true;
  buttons.forEach(b=>b.disabled=true);
  error.textContent='';
  const choice=button.dataset.choice;
  try{
   if(choice==='download')downloadWorkbook((await api('finish_export',{token})).file);
   await api('finish',{token,choice});
   dialog.close();
   activePlayoffTab=null;
   sessionStorage.removeItem('playoff-tab:'+state.login);
   await load();
  }catch(e){error.textContent=e.message}
  finally{pending=false;buttons.forEach(b=>b.disabled=false)}
 };
}
load().catch(e=>notice(e.message));

function importTeams(){
 modal(`<h2>Мәтіннен импорттау</h2><label>Әр жол — бір фракция<textarea id="import-text" rows="8" placeholder="Фракция атауы | Клуб | Бірінші спикер | Екінші спикер | Клэш"></textarea></label><p>Бөлгіш: | · Алғашқы төрт баған міндетті. Клэш міндетті емес.</p><p id="import-count" aria-live="polite"></p><div class="scroll"><table><thead><tr><th>Жол</th><th>Фракция</th><th>Клуб</th><th>Бірінші спикер</th><th>Екінші спикер</th><th>Клэш</th><th>Тексеру</th></tr></thead><tbody id="import-preview"></tbody></table></div><p id="import-error" role="alert"></p><button id="import-save" disabled>Тіркеу</button>`);
 $('dialog').classList.add('import-dialog');const field=$('#import-text'),save=$('#import-save');
 const preview=()=>{let good=0,bad=0;const names=new Set(t.teams.map(x=>x.name)),rows=[];field.value.split(/\r?\n/).forEach((line,i)=>{if(!line.trim())return;const c=line.split('|').map(x=>x.trim());if(JSON.stringify(c.slice(0,4))===JSON.stringify(['Фракция атауы','Клуб','Бірінші спикер','Екінші спикер'])&&(c.length===4||c.length===5&&c[4]==='Клэш'))return;let error='';if(c.length<4||c.length>5)error='4 немесе 5 баған болуы керек';else{const labels=['фракция атауы','клуб','бірінші спикер','екінші спикер'];const missing=c.slice(0,4).findIndex(x=>!x);if(missing>=0)error=labels[missing]+' көрсетілмеген';else if(names.has(c[0]))error='фракция қайталанады';names.add(c[0])}if(error)bad++;else good++;rows.push(`<tr><td>${i+1}</td>${Array.from({length:5},(_,j)=>`<td>${esc(c[j]||'')}</td>`).join('')}<td>${error?esc((i+1)+'-жолда '+error):'Дайын'}</td></tr>`)});$('#import-preview').innerHTML=rows.join('');$('#import-count').textContent=`${good} фракция дайын · ${bad} жолды түзету керек`;save.textContent=`${good} фракцияны тіркеу`;save.disabled=!good||!!bad};field.oninput=preview;preview();save.onclick=async()=>{save.disabled=true;field.disabled=true;try{await api('import_teams',{text:field.value});$('dialog').close();await load()}catch(e){$('#import-error').textContent=e.message}finally{field.disabled=false;preview()}};
}
