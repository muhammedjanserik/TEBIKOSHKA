const playoffLabels = {main:'Негізгі плей-офф', alpha:'Альфа', beta:'Бэтта', ld:'ЛД'};
let playoffContext = null;
let activePlayoffTab = null;

const sectionKeys = (second, ld) => [...(second ? ['alpha','beta'] : ['main']), ...(ld ? ['ld'] : [])];
const stageSizes = (format, advance) => format !== 'BPF' ? [2,4,8,16,32] :
  advance === 1 ? [4,16,64] : [4,8,16,32,64];

async function selectPlayoff(key) {
  if (cabinetSave && !(await cabinetSave)) return;
  if (draftPending) return;
  activePlayoffTab = key;
  sessionStorage.setItem('playoff-tab:'+state.login,key);
  render();
}

function playoffNavigation() {
  const p = state.tournament.postseason;
  const tabs = Object.keys(p.sections).map(key =>
    `<button class="secondary" aria-pressed="${playoffContext?.key===key}" onclick="selectPlayoff('${key}')">${playoffLabels[key]}</button>`);
  return `<div class="playoff-actions" aria-label="Плей-офф бөлімдері">
    ${tabs.join('')}<button class="secondary" onclick="selectPlayoff('settings')">Баптаулар</button>
    ${p.direct?'':'<button class="secondary" onclick="results()">Іріктеу рейтингтері</button>'}
    ${tabs.length && Object.values(p.sections).every(s=>s.champion!==null)?
      '<button id="finish" onclick="finishModal()">Турнирді аяқтау</button>':''}</div>`;
}

function renderPlayoff() {
  const p = t.postseason;
  const selected = activePlayoffTab || sessionStorage.getItem('playoff-tab:'+state.login);
  const key = selected==='settings'||p.sections[selected] ? selected : Object.keys(p.sections)[0] || 'settings';
  const section = p.sections[key];
  playoffContext = {key, section};
  if (key==='settings') { playoffSettings(p); return; }
  if (!section.rounds.length) { playoffRegistration(p,key); return; }
  t = {...t, ...section, status:'playoff'};
  if (section.champion===null) { round(); return; }
  shell(`${playoffNavigation()}<h1>${playoffLabels[key]}</h1>
    <div class="panel"><h2>Жеңімпаз · ${teamName(section.champion)}</h2></div>${playoffBracket(section)}`);
}

function playoffSettings(p) {
  const keys = Object.keys(p.sections);
  const format = p.sections.main?.format || p.sections.alpha?.format || t.format;
  const started = Object.values(p.sections).some(s=>s.rounds.length);
  const mainStarted = Object.entries(p.sections).some(([key,s])=>key!=='ld'&&s.rounds.length);
  shell(`${playoffNavigation()}<h1>Плей-офф баптаулары</h1><form class="panel" id="playoff-settings">
    ${p.direct?input('name','Турнир атауы',t.name):''}
    <label>Негізгі формат<select name="format" ${mainStarted?'disabled':''}>
      <option value="APF" ${format==='APF'?'selected':''}>АПФ</option>
      <option value="BPF" ${format==='BPF'?'selected':''}>БПФ</option></select></label>
    <label><input type="checkbox" name="second" ${keys.includes('beta')?'checked':''} ${started?'disabled':''}> Екінші лиганы қосу</label>
    <label><input type="checkbox" name="ld" ${keys.includes('ld')?'checked':''} ${started?'disabled':''}> ЛД қосу</label>
    <div id="section-settings"></div><p class="form-error" role="alert"></p><button>Сақтау</button></form>`);
  const form = $('#playoff-settings'), draft = {};
  for (const key of keys) draft[key] = {...p.sections[key]};
  const controls = form.elements;
  function update() {
    $('#section-settings').innerHTML = sectionKeys(controls.second.checked,controls.ld.checked).map(key=>{
      const fmt = key==='ld'?'LD':controls.format.value;
      const config = draft[key] ||= {advance:1,count:fmt==='BPF'?4:2,method:fmt==='BPF'?'random':'seeded'};
      if (fmt!=='BPF') config.advance=1;
      if (fmt==='BPF'&&config.method==='seeded') config.method='random';
      const counts = stageSizes(fmt,config.advance);
      if (!counts.includes(config.count)) config.count=counts[0];
      const sequence = [];
      const roomSize = fmt==='BPF'?4:2;
      for (let n=config.count;n>=roomSize;n=n/roomSize*config.advance) sequence.push(n);
      const locked = p.sections[key]?.rounds.length ? 'disabled' : '';
      const options = (entries,value) => entries.map(([val,label])=>
        `<option value="${val}" ${val===value?'selected':''}>${label}</option>`).join('');
      return `<fieldset data-section="${key}"><legend>${playoffLabels[key]}</legend>
        ${fmt==='BPF'?`<label>Келесі кезеңге өтеді<select name="advance" ${locked}>
          ${options([[1,'Тек 1-ранг'],[2,'1 және 2-ранг']],config.advance)}</select></label>`:''}
        <label>Бастапқы кезең<select name="count" ${locked}>${options(counts.map(n=>[n,fmt==='BPF'?
          `${n===4?'Финал · ':''}${n} фракция · ${n/4} рум`:
          `${n===2?'Финал':'1/'+(n/2)} · ${n} ${fmt==='LD'?'спикер':'фракция'}`]),config.count)}</select></label>
        <label>Жеребе тәсілі<select name="method" ${locked}>${options([
          ...(fmt==='BPF'?[]:[['seeded','Рейтингке негізделген олимпиадалық сетка']]),
          ['random','Әр кезең алдында жаңа кездейсоқ жеребе'],['manual','Таңдау құқығы']
        ],config.method)}</select></label>
        ${fmt==='BPF'?'<p>'+sequence.join(' → ')+' → чемпион</p>':''}</fieldset>`;
    }).join('');
  }
  form.onchange = e => {
    const key = e.target.closest('fieldset')?.dataset.section;
    if (key) draft[key][e.target.name] = e.target.name==='method'?e.target.value:Number(e.target.value);
    update();
  };
  form.onsubmit = async e => {
    e.preventDefault();
    const second=controls.second.checked, ld=controls.ld.checked;
    const enabled = sectionKeys(second,ld);
    const save = form.querySelector('button');
    save.disabled = true;
    try {
      await api('po_settings',{name:p.direct?controls.name.value:t.name,format:controls.format.value,
        second,ld,
        sections:Object.fromEntries(enabled.map(key=>[key,draft[key]]))});
      activePlayoffTab = enabled[0];
      sessionStorage.setItem('playoff-tab:'+state.login,activePlayoffTab);
      await load();
    } catch (error) { form.querySelector('.form-error').textContent=error.message; }
    finally { save.disabled=false; }
  };
  update();
}

function playoffRegistration(p,key) {
  const ld = key==='ld';
  const rows = ld ? p.speakers : p.teams;
  const groups = Object.entries(p.sections).filter(([id])=>(id==='ld')===ld);
  let total = 0;
  const limits = groups.map(([id,s])=>({id,end:total+=s.count}));
  t = {...t,teams:rows};
  const missing = Math.max(0,total-rows.length);
  shell(`${playoffNavigation()}<h1>${ld?'ЛД спикерлерін тіркеу':'Плей-офф фракцияларын тіркеу'}</h1>
    <div class="playoff-actions"><button onclick="judgeModal()">Төреші қосу</button>
    <button class="secondary" onclick="modal(judgeList())">Төрешілерді өңдеу</button>
    ${ld?'':'<button class="secondary" onclick="importTeams()">Мәтіннен импорттау</button>'}</div>
    <div id="qualification-order" class="panel">${rows.map((item,i)=>{
      const group=limits.find(limit=>i<limit.end);
      const boundary=limits.find(limit=>i+1===limit.end);
      return `<div class="qualifier" data-rank-index="${i}">
        <span>${i+1}</span><button class="secondary reorder-handle" draggable="true"
          title="Сүйреңіз немесе орын таңдаңыз" aria-label="${esc(item.name)} орнын өзгерту">⠿</button>
        <div><b>${teamName(item.id)}</b><small>${[item.club,...item.speakers].filter(Boolean).map(esc).join(' · ')}</small></div>
        <small>${group?playoffLabels[group.id]:'Өтпейді'}</small>
        <button class="secondary" onclick="teamModal(${item.id})">Өңдеу</button></div>
        ${boundary?'<div class="cutoff">'+playoffLabels[boundary.id]+' шегі</div>':''}`;
    }).join('')}<button class="secondary" onclick="teamModal()">${ld?'Спикер қосу':'Фракция қосу'}</button></div>
    <div class="playoff-actions"><span>${rows.length} қатысушы · ${total} орын${missing?' · '+missing+' қатысушы жетіспейді':''}</span>
    <button id="playoff-start" ${missing?'disabled':''}>Бастау</button></div>`);
  $('#playoff-start').onclick = () => act('po_start',{section:key});
  bindRankingOrder(rows,key);
}

function bindRankingOrder(rows,key) {
  const list = $('#qualification-order');
  let source = null, marker = null, after = false, pointer = null, frame = null;
  function clear() {
    cancelAnimationFrame(frame);
    marker?.classList.remove('insert-before','insert-after');
    source = marker = pointer = frame = null;
  }
  function showTarget() {
    const target = document.elementFromPoint(pointer.x,pointer.y)?.closest('.qualifier');
    if (!target) return;
    marker?.classList.remove('insert-before','insert-after');
    marker=target;
    const bounds=target.getBoundingClientRect();
    after=pointer.y>bounds.top+bounds.height/2;
    marker.classList.add(after?'insert-after':'insert-before');
  }
  function scroll() {
    if (source===null||!pointer) {frame=null;return;}
    const edge=90;
    const delta=pointer.y<edge ? pointer.y-edge :
      pointer.y>innerHeight-edge ? pointer.y-(innerHeight-edge) : 0;
    if (delta) {window.scrollBy(0,delta/4);showTarget();}
    frame=requestAnimationFrame(scroll);
  }
  function move(from,to) {
    if (from===to) return;
    const ids=rows.map(row=>row.id);
    ids.splice(to,0,ids.splice(from,1)[0]);
    return act('po_order',{section:key,ids});
  }
  list.querySelectorAll('.reorder-handle').forEach((handle,i)=>{
    handle.ondragstart=e=>{
      source=i;
      e.dataTransfer.setData('text/plain',String(i));
      e.dataTransfer.effectAllowed='move';
      e.dataTransfer.setDragImage(handle.closest('.qualifier'),20,20);
    };
    handle.ondragend=clear;
    handle.onclick=()=>{
      modal(`<h2>Орынды өзгерту</h2><form id="order-position"><label>Жаңа орын
        <input name="position" type="number" min="1" max="${rows.length}" value="${i+1}" required></label>
        <button>Сақтау</button></form>`);
      $('#order-position').onsubmit=e=>{
        e.preventDefault();
        const to=Number(e.target.elements.position.value)-1;
        $('dialog').close(); move(i,to);
      };
    };
  });
  $('#app').ondragenter=$('#app').ondragover=e=>{
    if (source===null||!list.isConnected) return;
    e.preventDefault();
    e.dataTransfer.dropEffect='move';
    pointer={x:e.clientX,y:e.clientY};
    showTarget();
    if (frame===null) frame=requestAnimationFrame(scroll);
  };
  $('#app').ondrop=e=>{
    if (source===null||!marker||!list.isConnected) return;
    e.preventDefault();
    const from=source, at=Number(marker.dataset.rankIndex)+Number(after);
    clear(); move(from,at-(from<at?1:0));
  };
}

function playoffStageName(format, count) {
  if (format === 'BPF') return count===4 ? 'Финал' : `${count} фракция · ${count/4} рум`;
  return count===2 ? 'Финал' : '1/'+count/2;
}

function playoffBracket(section) {
  const {format, advance, method, rounds, count} = section;
  const size = P[format].length;
  const bpf = format === 'BPF';
  const cardWidth = 228, columnWidth = 284;
  const cardHeight = bpf ? 142 : 94;
  const height = (cardHeight+14)*count/size;
  const columns = [];
  for (let matches=count/size; matches>=1; matches=matches/size*advance) {
    const stage = rounds[columns.length];
    columns.push({
      stage, matches, name:stage?.name || playoffStageName(format,matches*size),
      center:index => (index+.5)*height/matches
    });
  }
  const paths = [];
  for (let index=1; index<columns.length; index++) {
    const from=columns[index-1], to=columns[index];
    for (let roomIndex=0; roomIndex<from.matches; roomIndex++) {
      const source = from.stage?.rooms[roomIndex];
      let destinations=[];
      if (source && from.stage.confirmed && to.stage?.confirmed) {
        const result = from.stage.results[roomIndex];
        const qualifiers = source.teams.filter(id=>result?.[id]?.rank<=advance);
        destinations = to.stage.rooms.flatMap((room,destination)=> {
          const routed=qualifiers.filter(id=>room.teams.includes(id));
          return routed.length ? [{destination,routed}] : [];
        });
      } else if (method==='seeded') {
        destinations=[{destination:Math.floor(roomIndex/2),routed:[]}];
      }
      for (const {destination,routed} of destinations) {
        const left=(index-1)*columnWidth+cardWidth, right=index*columnWidth;
        const top=from.center(roomIndex), bottom=to.center(destination);
        const label=routed.map(id=>teamName(id)).join(', ');
        paths.push(`<path class="${routed.length?'':'projected'}" data-from="${index-1}:${roomIndex}" data-to="${index}:${destination}" d="M${left} ${top} H${(left+right)/2} V${bottom} H${right}">${label?'<title>'+label+'</title>':''}</path>`);
      }
    }
  }
  const width=(columns.length-1)*columnWidth+cardWidth;
  return `<section class="panel" aria-label="Плей-офф сеткасы"><div class="bracket-scroll" tabindex="0">
    <div class="bracket" style="width:${width}px">
      <div class="bracket-headings">${columns.map(column=>`<h2>${esc(column.name)}</h2>`).join('')}</div>
      <div class="bracket-games" style="height:${height}px">
        <svg class="bracket-links" width="${width}" height="${height}" aria-hidden="true">${paths.join('')}</svg>
        ${columns.map(({stage,matches,center},columnIndex)=>Array.from({length:matches},(_,roomIndex)=>{
          const room=stage?.confirmed ? stage.rooms[roomIndex] : null;
          const result=stage?.results[roomIndex];
          const editable=room && section.champion===null && stage===rounds.at(-1);
          const entries=room ? room.teams.map(id=>{
            const rank=result?.[id]?.rank;
            const winner=rank===1;
            const qualified=bpf && matches>1 && rank<=advance;
            return `<span class="bracket-player ${winner?'winner':''} ${qualified?'qualified':''}">
              <span>${teamName(id)}</span>
              ${bpf&&rank?`<small>${rank}-ранг${matches===1&&winner?' · Чемпион':qualified?' · Өтті':''}</small>`:
                winner?`<small>${matches===1?'Чемпион':'Жеңімпаз'}</small>`:''}
            </span>`;
          }).join('') : '<span class="bracket-placeholder">Қарсыластар жеребеден кейін анықталады</span>';
          const tag=editable?'button':'div';
          return `<${tag} class="bracket-game ${editable?'editable':''}" data-game="${columnIndex}:${roomIndex}"
              ${editable?`type="button" onclick="playoffResultModal(${roomIndex})"`:''}
              style="left:${columnIndex*columnWidth}px;top:${center(roomIndex)-cardHeight/2}px;width:${cardWidth}px;height:${cardHeight}px">
            <span class="bracket-game-label">${room?esc(room.cabinet)+' кабинеті':`${roomIndex+1}-ойын`}</span>
            ${entries}
          </${tag}>`;
        }).join('')).join('')}
      </div>
    </div>
  </div></section>`;
}

function playoffResults(section,stage,done) {
  shell(`${playoffNavigation()}<h1>${esc(stage.name)} · Нәтижелер</h1>
    <nav><div class="round-result-actions">
      <button class="secondary" id="random-results">Рандом нәтижелер</button>
      <button id="next" ${done?'':'disabled'}>${stage.rooms.length===1?'Жеңімпазды бекіту':'Келесі кезең →'}</button>
    </div></nav>${playoffBracket(section)}`);
  if ($('#random-results')) $('#random-results').onclick=()=>fillRandom(stage.number);
  $('#next').onclick=()=>act('next',{number:stage.number});
}

function playoffResultModal(roomIndex) {
  const stage=t.rounds.at(-1), room=stage.rooms[roomIndex], bpf=t.format==='BPF';
  const saved=stage.results[roomIndex] || {};
  modal(`<h2>${esc(room.cabinet)} кабинеті</h2><form id="result">
    <div class="playoff-result-options">${room.teams.map(id=>bpf?
      `<label class="playoff-rank">${teamName(id)}<select name="rank${id}" aria-label="${teamName(id)} рангі">
        <option value="">Ранг таңдаңыз</option>${[1,2,3,4].map(rank=>
          `<option value="${rank}" ${saved[id]?.rank===rank?'selected':''}>${rank}</option>`).join('')}</select></label>`:
      `<label class="playoff-winner"><input type="radio" name="winner" value="${id}" ${saved[id]?.rank===1?'checked':''}>
        <span>${teamName(id)}</span></label>`).join('')}</div>
    <p class="form-error" id="result-error" role="alert"></p><button>Сақтау</button>
  </form>`);
  const dialog=$('dialog'), form=$('#result'), ranks=[...form.querySelectorAll('select')];
  dialog.classList.add('playoff-result-dialog');
  function syncRanks() {
    const taken=ranks.map(select=>select.value).filter(Boolean);
    ranks.forEach(select=>[...select.options].forEach(option=>{
      option.disabled=option.value!==select.value && taken.includes(option.value);
    }));
  }
  form.oninput=()=>{syncRanks();$('#result-error').textContent='';};
  syncRanks();
  form.onsubmit=async event=>{
    event.preventDefault();
    const fields=new FormData(form);
    const winner=fields.get('winner');
    const values=Object.fromEntries(room.teams.map(id=>[id,{rank:bpf?Number(fields.get('rank'+id)):String(id)===winner?1:2}]));
    if (bpf ? new Set(Object.values(values).map(value=>value.rank)).size!==4 ||
        Object.values(values).some(value=>!value.rank) : !winner) {
      $('#result-error').textContent=bpf?'Әр фракцияға бірегей 1–4 ранг таңдаңыз.':'Жеңімпазды таңдаңыз.';
      return;
    }
    const save=form.querySelector('button');
    save.disabled=true;
    try {
      await api('result',{number:stage.number,room:roomIndex,values});
      dialog.close();
      await load();
    } catch(error) { form.querySelector('.form-error').textContent=error.message; }
    finally { save.disabled=false; }
  };
}

async function fillRandom(number) {
  const button=$('#random-results');
  button.disabled=true;
  try {
    const result=await api('random_results',{number});
    await load();
    notice(`${result.filled} румның нәтижесі сақталды`);
  } catch(error) { notice(error.message); }
  finally { button.disabled=false; }
}

async function downloadRatings() {
  try {
    const result=await api('ratings_export');
    const bytes=Uint8Array.from(atob(result.file),c=>c.charCodeAt(0));
    const url=URL.createObjectURL(new Blob([bytes],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}));
    const link=document.createElement('a'); link.href=url; link.download='ratings.xlsx'; link.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  } catch(error) { notice(error.message); }
}
