import base64
import re
import unicodedata
import sys, os, json, sqlite3, secrets, hashlib, time, random, itertools, io, zipfile, math
from errno import EADDRINUSE
from decimal import Decimal, ROUND_HALF_UP
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http.cookies import SimpleCookie
from xml.sax.saxutils import escape

if __name__ == '__main__':
 sys.modules['app'] = sys.modules[__name__]

DB=os.environ.get('TAB_DB','tab.sqlite3')
SETUP_API_VERSION=6
POSITIONS={'APF':['Үкімет','Оппозиция'],'BPF':['Ашушы үкімет','Ашушы оппозиция','Жабушы үкімет','Жабушы оппозиция']}
CLUB_EMOJIS=('🐾','🐱','🦊','🐼','🐯','🦁','🐸','🐨','🐧','🦉','🦋','🐝','🐙','🐳','🦄','🐢','🦀','🦜','🐬','🦔','🌻','🌵','🍀','🍄','🌈','⭐','🔥','⚡','🌙','🍒','🍋','🍉','🥑','🎯','🎨','🎸','🚀','🧩','💎','🏆','🎈','🪁','🦚','🦩','🦦','🦥','🐿️','🦌','🐲','🌸','🌊','🪐','🍓','🥝','🍊','🎲','🎭','🎺','⛵','🏔️','🪷','🍍','🦕','🦈')
def ensure_club_emojis(t):
 """Assign once, retaining even unused clubs so later re-registration is stable."""
 changed='club_emojis' not in t
 mapping=t.setdefault('club_emojis',{})
 for team in t['teams']:
  club=(team.get('club') or '').strip()
  if club and not mapping.get(club):
   available=[emoji for emoji in CLUB_EMOJIS if emoji not in mapping.values()]
   mapping[club]=random.choice(available or CLUB_EMOJIS); changed=True
 return changed

POSITIONS['LD'] = ['Бірінші спикер','Екінші спикер']

def connect():
 from database import database_url
 url=database_url() if os.environ.get('VERCEL') else None
 if url:
  from database import PostgresConnection
  return PostgresConnection(url)
 if os.environ.get('VERCEL'):
  raise RuntimeError('Connect a PostgreSQL database in Vercel Storage and redeploy')
 c=sqlite3.connect(DB,timeout=30); c.row_factory=sqlite3.Row
 c.executescript('CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,login TEXT UNIQUE,password TEXT); CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,user INTEGER,expires REAL); CREATE TABLE IF NOT EXISTS tournaments(user INTEGER UNIQUE,data TEXT);')
 return c
def password(p,s=None):
 s=s or secrets.token_hex(16)
 return s+':'+hashlib.scrypt(p.encode(),salt=s.encode(),n=16384,r=8,p=1).hex()
def verify(p,h): return secrets.compare_digest(password(p,h.split(':')[0]),h)
def require(ok,msg):
 if not ok: raise ValueError(msg)
def minimum(t): return len(t['teams'])//len(POSITIONS[t['format']])
def history(t):
 pos={x['id']:[0]*len(POSITIONS[t['format']]) for x in t['teams']}; pairs={}; byes={x['id']:0 for x in t['teams']}
 for r in t['rounds']:
  if not r['confirmed']: continue
  if r['bye'] is not None: byes[r['bye']]+=1
  for room in r['rooms']:
   for i,a in enumerate(room['teams']): pos[a][i]+=1
   for a,b in itertools.combinations(sorted(room['teams']),2): pairs[a,b]=pairs.get((a,b),0)+1
 return pos,pairs,byes
def speaker_at(slot, number):
 return next(i for i in range(len(slot)-1, -1, -1) if slot[i]['from'] <= number)

def score_cents(score):
 return int((Decimal(str(score))*100).to_integral_value(rounding=ROUND_HALF_UP))

def score_number(cents):
 return cents//100 if cents%100==0 else cents/100

def result_score(value,previous,low,high):
 require(type(value) in (int,float,str),'Спикер балдарын санмен енгізіңіз')
 raw=str(value).strip()
 require(re.fullmatch(r'[0-9]+(?:[.,][0-9]+)?',raw),'Спикер балдарын санмен енгізіңіз')
 decimal=Decimal(raw.replace(',','.'))
 require(decimal.as_tuple().exponent>=-2,'Баллда ең көбі екі ондық таңба болуы керек')
 if previous is not None and decimal==Decimal(score_cents(previous))/100:
  return previous
 require(decimal>=Decimal(str(low)) and (high is None or decimal<=Decimal(str(high))),
         f'Спикер балдары {low}–{high if high is not None else "шектеусіз"} аралығында болуы керек')
 result=score_number(score_cents(decimal))
 require(Decimal(str(result))==decimal,'Баллды дәл сақтау үшін кішірек мән енгізіңіз')
 return result

def rankings(t):
 teams=[]; speakers=[]
 count=t.get('count',len(t['rounds']))
 for team in t['teams']:
  cells=[]; points=0
  slots=team.get('roster') or [[{'name':name,'from':1}] for name in team['speakers']]
  individual=[[{'name':person['name'],'team':team['name'],'team_id':team['id'],
                'cells':[None]*count,'total':0} for person in slot] for slot in slots]
  for number,r in enumerate(t['rounds'],1):
   v=next((group[str(team['id'])] for group in r['results'].values() if str(team['id']) in group),None)
   if not v:
    cells.append(None)
    continue
   points+=(1 if v['rank']==1 else 0) if t['format']=='APF' else 4-v['rank']
   cells.append({'rank':v['rank'],'score':sum(map(score_cents,v['scores'])),'bye':r.get('bye')==team['id']})
   for i,score in enumerate(v['scores']):
    individual[i][speaker_at(slots[i],number)]['cells'][number-1]=score_cents(score)
  teams.append(dict(team,cells=cells,points=points,total=sum(c['score'] for c in cells if c)))
  for i,(slot,rows) in enumerate(zip(slots,individual)):
   for person,row in zip(slot,rows):
    row['id']=person.get('id',f"{team['id']}:{i}:{person['from']}")
    row['total']=sum(score for score in row['cells'] if score is not None)
    if person['from']<=len(t['rounds']) or len(slot)==1:
     speakers.append(row)
 teams.sort(key=lambda x:(-x['points'],-x['total'])); speakers.sort(key=lambda x:-x['total'])
 for rows,keys in [(teams,['points','total']),(speakers,['total'])]:
  prev=None
  for i,x in enumerate(rows):
   val=tuple(x[k] for k in keys); x['place']=rows[i-1]['place'] if val==prev else i+1; prev=val
 for team in teams:
  for cell in team['cells']:
   if cell: cell['score']=score_number(cell['score'])
 for speaker in speakers:
  speaker['cells']=[score_number(score) if score is not None else None for score in speaker['cells']]
 for row in teams+speakers:
  row['total']=score_number(row['total'])
 return teams,speakers
def assignment(costs):
 # Hungarian algorithm. Infinite edges are forbidden, not penalized.
 m=len(costs)
 u=[0]*(m+1); v=[0]*(m+1); matched=[0]*(m+1); way=[0]*(m+1)
 for a in range(1,m+1):
  matched[0]=a; j0=0; dist=[float('inf')]*(m+1); used=[False]*(m+1)
  while True:
   used[j0]=True; i0=matched[j0]; delta=float('inf'); j1=0
   for j in range(1,m+1):
    if not used[j]:
     cur=costs[i0-1][j-1]-u[i0]-v[j]
     if cur<dist[j]: dist[j]=cur; way[j]=j0
     if dist[j]<delta: delta=dist[j]; j1=j
   if delta==float('inf'): return None
   for j in range(m+1):
    if used[j]: u[matched[j]]+=delta; v[j]-=delta
    else: dist[j]-=delta
   j0=j1
   if matched[j0]==0: break
  while True:
   j1=way[j0]; matched[j0]=matched[j1]; j0=j1
   if j0==0: break
 return matched

def bp_shortage(allowed):
 # Capacitated Hall condition. Only 15 non-empty subsets of positions.
 for mask in range(1,16):
  confined=[a for a,options in allowed.items() if not options & ~mask]
  capacity=mask.bit_count()*(len(allowed)//4)
  if len(confined)>capacity:
   names=', '.join(p for i,p in enumerate(POSITIONS['BPF']) if mask & (1<<i))
   return confined,f'{names}: {len(confined)} фракцияға {capacity} орын ғана бар.',mask
 return None

def bp_groups(ids,ratings,pos,pairs,n,count):
 # Ideal rooms are consecutive quartets in descending score order.
 # Minimize sum((4*score - ideal room sum)**2) over ALL position slots.
 # By rearrangement, a sorted grouping is optimal whenever feasible.
 ordered=sorted(ratings.values(),reverse=True)
 targets=[sum(ordered[k:k+4]) for k in range(0,len(ids),4)]
 allowed={a:sum(1<<p for p in range(4) if n>4 or not pos[a][p]) for a in ids}
 shortage=bp_shortage(allowed)
 if shortage: raise ValueError('Қайталаусыз жеребе мүмкін емес. '+shortage[1])
 # After round four, minimize prior uses first (increment of squared counts).
 weight=len(ids)*(4*(max(ordered)-min(ordered)))**2+1
 random.shuffle(ids)
 slots=list(range(len(ids)))
 random.shuffle(slots)
 costs=[[pos[a][j%4]*weight+(4*ratings[a]-targets[j//4])**2
         if allowed[a] & (1<<(j%4)) else math.inf for j in slots] for a in ids]
 # With clean history the unused graph is regular, so every matching
 # extends. Legacy repeats after round two may constrain round four.
 pending=[frozenset()]
 seen=set()
 best=None
 failure=''
 while pending:
  blocked=pending.pop()
  if blocked in seen: continue
  seen.add(blocked)
  matrix=costs
  if blocked:
   matrix=[[math.inf if (a,j%4) in blocked else c for j,c in zip(slots,row)]
           for a,row in zip(ids,costs)]
  match=assignment(matrix)
  if not match: continue
  value=sum(matrix[i-1][j] for j,i in enumerate(match[1:]))
  if best and value>=best[0]: continue
  placed=[None]*len(ids)
  for j,i in zip(slots,match[1:]): placed[j]=ids[i-1]
  if n==3 and count>=4:
   chosen={a:j%4 for j,a in enumerate(placed)}
   conflict=bp_shortage({a:allowed[a] & ~(1<<chosen[a]) for a in ids})
   if conflict:
    # Any solution must change at least one of the confined teams.
    failure=conflict[1]
    pending.extend(blocked|{(a,chosen[a])} for a in conflict[0] if not conflict[2] & (1<<chosen[a]))
    continue
  best=value,placed
 if not best: raise ValueError('4-раундқа бос позиция жетпейді. '+failure)
 groups=[best[1][k:k+4] for k in range(0,len(ids),4)]
 # Local improvements preserve position and optimal score cost exactly.
 def meetings(a,room,p):
  return sum(pairs.get(tuple(sorted((a,b))),0) for q,b in enumerate(room) if p!=q)
 if pairs:
  moves=list(itertools.product(itertools.combinations(range(len(groups)),2),range(4)))
  random.shuffle(moves)
  for (i,j),p in moves:
   left,right=groups[i],groups[j]
   a,b=left[p],right[p]
   if targets[i]!=targets[j] and ratings[a]!=ratings[b]: continue
   if meetings(a,right,p)+meetings(b,left,p)<meetings(a,left,p)+meetings(b,right,p):
    left[p],right[p]=b,a
 groups.sort(key=lambda g:-sum(ratings[a] for a in g))
 return groups

def draw(t):
 n=len(t['rounds'])+1; size=len(POSITIONS[t['format']]); ids=[x['id'] for x in t['teams']]; pos,pairs,byes=history(t); bye=None
 if len(ids)%size:
  low=min(byes.values()); bye=random.choice([i for i in ids if byes[i]==low]); ids.remove(bye)
 ratings={i:0 for i in ids}
 if n>1 and (t['high']=='all' or (t['high']=='previous' and n in t['high_rounds'])):
  rounds=t['rounds'] if t['high']=='all' else t['rounds'][-1:]
  for r in rounds:
   for result in r['results'].values():
    for k,v in result.items():
     if int(k) in ratings: ratings[int(k)]+= (1 if v['rank']==1 else 0) if t['format']=='APF' else 4-v['rank']
 if t['format']=='BPF':
  groups=bp_groups(ids,ratings,pos,pairs,n,t.get('count',4))
  old=t['rounds'][-1]['rooms'] if t['rounds'] else []
  rooms=[dict(teams=g,judges=[],cabinet=old[i]['cabinet'] if i<len(old) else str(i+1))
         for i,g in enumerate(groups)]
  return dict(number=n,rooms=rooms,bye=None,confirmed=False,results={})
 # Equal-score draws use a global minimum-cost position assignment. This
 # avoids trapping a team in a repeated position through random room grouping.
 buckets=None
 if len(set(ratings.values()))<=1 and ids:
  m=len(ids); capacities=m//size; slots=[p for p in range(size) for _ in range(capacities)]
  costs=[[pos[a][p]*100000+random.randrange(100) for p in slots] for a in ids]
  matched=assignment(costs)
  buckets=[[] for _ in range(size)]
  for j in range(1,m+1): buckets[slots[j-1]].append(ids[matched[j]-1])
 best=None
 for attempt in range(160):
  order=ids[:]; random.shuffle(order); order.sort(key=lambda i:-ratings[i]); rooms=[]; cost=0
  if buckets:
   for bucket in buckets: random.shuffle(bucket)
   order=[buckets[p][i] for i in range(len(buckets[0])) for p in range(size)]
  # Equal scores are shuffled; score distance remains the primary room criterion.
  for k in range(0,len(order),size):
   group=order[k:k+size]; perms=list(itertools.permutations(group)); random.shuffle(perms)
   group=tuple(group) if buckets else min(perms,key=lambda p:sum(pos[a][i] for i,a in enumerate(p)))
   cost+=sum(pos[a][i] for i,a in enumerate(group))*100000+sum(pairs.get(tuple(sorted((a,b))),0) for a,b in itertools.combinations(group,2))
   old=t['rounds'][-1]['rooms'] if t['rounds'] else []
   rooms.append({'cabinet':old[k//size]['cabinet'] if k//size<len(old) else str(k//size+1),'teams':list(group),'judges':[]})
  if best is None or cost<best[0]: best=(cost,rooms)
 return {'number':n,'rooms':best[1],'bye':bye,'confirmed':False,'results':{}}
def ready(t):
 require(len(t['teams'])>=2 if t['format']=='APF' else len(t['teams'])>=4,'Фракциялар жеткіліксіз')
 require(t['format']!='BPF' or len(t['teams'])%4==0,'БПФ: фракциялар саны төртке бөлінуі керек')
 require(t['format']!='APF' or len(t['teams'])%2==0 or t.get('allow_bye'),'Тақ құрам үшін автожеңісті растаңыз')
 require(len(t['judges'])>=minimum(t),'Төрешілер жеткіліксіз')
def complete(r): return set(r['results'])==({str(i) for i in range(len(r['rooms']))}|({'bye'} if r['bye'] is not None else set()))
def export(t, qualification_only=False):
 teams,speakers=rankings(t); rounds=t['count']
 team_headers=[f'{n}-раунд · {label}' for n in range(1,rounds+1) for label in ('Нәтиже','Балл')]
 team_rows=[['Орын','Фракция',*team_headers,'Командалық ұпай','Спикерлік балл']]
 for team in teams:
  cells=[item for cell in team['cells'] for item in
         ([('Автожеңіс' if cell['bye'] else cell['rank']),cell['score']] if cell else [None,None])]
  team_rows.append([team['place'],team['name'],*cells,team['points'],team['total']])
 speaker_rows=[['Орын','Аты-жөні','Фракция',*[f'{i+1}-раунд' for i in range(rounds)],'Жалпы балл']]
 speaker_rows.extend([x['place'],x['name'],x['team'],*x['cells'],x['total']] for x in speakers)
 sheets=[('Фракциялар рейтингі',team_rows),('Спикерлер рейтингі',speaker_rows)]
 if t.get('postseason',{}).get('direct'): sheets=[]
 if not qualification_only:
  from playoff import workbook_sheets
  sheets.extend(workbook_sheets(t))
 sheets=[(name,[[t.get('name','')],*rows]) for name,rows in sheets]
 out=io.BytesIO()
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'+''.join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1,len(sheets)+1))+'</Types>')
  z.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
  z.writestr('xl/workbook.xml','<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'+''.join(f'<sheet name="{name}" sheetId="{i}" r:id="rId{i}"/>' for i,(name,_) in enumerate(sheets,1))+'</sheets></workbook>')
  z.writestr('xl/_rels/workbook.xml.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+''.join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1,len(sheets)+1))+'</Relationships>')
  for i,(_,rows) in enumerate(sheets,1):
   xml=[]
   for row in rows:
    xml.append('<row>'+''.join(f'<c><v>{v}</v></c>' if isinstance(v,(int,float)) else '<c t="inlineStr"><is><t>'+escape(str(v or ''))+'</t></is></c>' for v in row)+'</row>')
   z.writestr(f'xl/worksheets/sheet{i}.xml','<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'+''.join(xml)+'</sheetData></worksheet>')
 return out.getvalue()

def score_limits(t,d):
 low=d.get('score_min',t.get('score_min',0)); high=d.get('score_max',t.get('score_max',100))
 require(all(type(v) in (int,float) and math.isfinite(v) for v in (low,high)),'Балл шектерін санмен енгізіңіз')
 require(0<=low<=high,'Минимум балл нөлден кем емес және максимум баллдан аспауы керек')
 return {'score_min':low,'score_max':high}

def random_score_bounds(t):
 low = Decimal(str(t.get('score_min', 0)))
 high = Decimal(str(t.get('score_max', 100)))
 first, last = math.floor(low), math.floor(high)
 first += Decimal(f'{first}.01') < low
 last -= Decimal(f'{last}.01') > high
 require(first <= last, 'Балл аралығында .01-мен аяқталатын мән жоқ')
 return first, last

def random_speaker_score(bounds):
 score = f'{random.randint(*bounds)}.01'
 value = float(score)
 require(str(value) == score, '.01 дәлдігін сақтау үшін балл шектерін азайтыңыз')
 return value

def qualification_access(t):
 active = not t.get('postseason') and t['status'] in ('active','results')
 rounds = t.get('rounds', [])
 current = rounds[-1] if rounds else None
 return dict(edit=active, locked=bool(rounds) or t['status']!='setup',
             redraw=bool(active and t['status']=='active' and current and not current['confirmed'] and not current['results']),
             minimum_count=max((r['number'] for r in rounds if r['results']),default=1))

def round_limits(t):
 return dict(score_min=t.get('score_min',0),score_max=t.get('score_max'))

def qualification_settings(t,d):
 access=qualification_access(t)
 require((t['status']=='setup' and not access['locked']) or access['edit'],'Баптауларды өзгертуге болмайды')
 fmt=d.get('format',t['format'])
 require(not access['locked'] or fmt==t['format'],'Бірінші жеребеден кейін формат бекітілген')
 require(isinstance(d.get('name'),str) and d['name'].strip() and fmt in ('APF','BPF'),'Атау мен форматты енгізіңіз')
 count=d.get('count')
 require(type(count)==int and 1<=count<=30,'Раунд саны: 1–30')
 require(count>=access['minimum_count'],f"{access['minimum_count']}-раундта сақталған нәтиже бар. Оны алып тастауға болмайды.")
 high=d.get('high') or 'none'
 selected=d.get('high_rounds',[])
 require(high in ('none','previous','all'),'High/Low режимі қате')
 require(isinstance(selected,list) and all(type(n)==int and 2<=n<=count for n in selected),'Раунд таңдауы қате')
 limits=score_limits(t,d)
 rounds=t['rounds']
 require(count>=len(rounds) or d.get('remove_draw') is True,'Артық жеребені алып тастауды растаңыз')
 old_bounds=[t.get('score_min',0),t.get('score_max')]
 new_bounds=[limits['score_min'],limits['score_max']]
 outside=False
 if old_bounds!=new_bounds:
  for r in rounds:
   if r is not rounds[-1] or t['status']=='results' or t.get('qualification_summary_pending'):
    r.setdefault('limits',round_limits(t))
   outside |= any(not new_bounds[0]<=score<=new_bounds[1] for group in r['results'].values()
                  for result in group.values() for score in result['scores'])
 t.update(limits,name=d['name'].strip(),format=fmt,count=count,
          high='none' if high=='previous' and not selected else high,high_rounds=selected)
 if t['status']=='setup':
  return_to_start=t.pop('return_to_start',False)
  t.update(setup_stage='registration',registration_complete=False,step=2)
  if return_to_start:
   try: ready(t)
   except ValueError: pass
   else: t.update(setup_stage='start',registration_complete=True,step=5)
 elif count<len(rounds):
  del rounds[count:]
  t.update(status='active',qualification_summary_pending=True)
 elif (t['status']=='results' or t.get('qualification_summary_pending')) and count>len(rounds):
  t['status']='active'
  t.pop('qualification_summary_pending',None)
  rounds.append(draw(t))
 return {'outside_scores':outside}

def normalized_name(name):
 return ' '.join(unicodedata.normalize('NFC',name).split()).lower()

def clash_fields(t,text,existing=()):
 require(isinstance(text,str),'Фракция атауларын мәтінмен енгізіңіз')
 previous={normalized_name(item['name']): item for item in existing}
 factions={team['id']:team for team in t.get('postseason',{}).get('teams',[])+t['teams']}
 entries={}
 for raw in text.split(','):
  name=' '.join(raw.split())
  if not name: continue
  key=normalized_name(name)
  ids={id_ for id_,team in factions.items() if normalized_name(team['name'])==key}
  prior=previous.get(key,{})
  ids.update(id_ for id_ in prior.get('ids',[]) if id_ in factions)
  entries[key]=dict(name=name,ids=sorted(ids),ambiguous=len(ids)>1)
 return list(entries.values())

def bind_judge_clashes(t):
 for judge in t['judges']:
  entries=judge.get('team_clashes',[])
  judge['team_clashes']=clash_fields(t,','.join(x['name'] for x in entries),entries)

def judge_preview(t,text):
 require(isinstance(text,str),'Мәтінді енгізіңіз')
 seen=set()
 registered={normalized_name(j['name']) for j in t['judges']}
 rows=[]; errors=[]
 for number,line in enumerate(re.split(r'\r\n|[\r\n]',text),1):
  if not line.strip(): continue
  cells=line.split('|')
  name=cells[0].strip()
  if len(cells)>2 or not name:
   errors.append(f'{number}-жол: '+('бір ғана | белгісін қолданыңыз' if len(cells)>2 else 'төрешінің аты бос'))
   continue
  key=normalized_name(name)
  status='Бұрын тіркелген' if key in registered else 'Мәтінде қайталанған' if key in seen else ''
  rows.append(dict(name=name,team_clashes=clash_fields(t,cells[1] if len(cells)==2 else ''),status=status))
  seen.add(key)
 return dict(rows=rows,errors=errors,count=sum(not row['status'] for row in rows))

def check_rooms(t,r,rooms,confirming):
 for i,room in enumerate(rooms):
  if str(i) in r['results']:
   require(room['teams']==r['rooms'][i]['teams'],'Нәтижесі бар ойынның позициялары бекітілген')
 if t['format']!='BPF' or r['number']>4: return
 pos=history(dict(t,rounds=t['rounds'][:-1]))[0]
 old={a:p for room in r['rooms'] for p,a in enumerate(room['teams'])}
 chosen={a:p for room in rooms for p,a in enumerate(room['teams'])}
 # Metadata-only drafts must work even on old, invalid draws. A first
 # confirmation still validates every slot, including unmodified ones.
 if old==chosen and (r.get('editing') or not confirming): return
 for a,p in chosen.items():
  if pos[a][p] and not (r.get('editing') and old[a]==p):
   name=next(x.get('name',str(a)) for x in t['teams'] if x['id']==a)
   raise ValueError(f'{name} «{POSITIONS["BPF"][p]}» позициясында бұрын ойнаған.')
 if r['number']==3 and t['count']>=4:
  conflict=bp_shortage({a:sum(1<<p for p in range(4) if not pos[a][p] and chosen[a]!=p) for a in chosen})
  if conflict: raise ValueError('4-раундта қайталау болады. '+conflict[1])

def public_order(r):
 # Stable room keys are the original array indices, also used by results.
 if 'public_order' in r: return
 order=list(range(len(r['rooms'])))
 if len(order)>1:
  while order==sorted(order): secrets.SystemRandom().shuffle(order)
 r['public_order']=order

def mutate(t,action,d):
 if action=='settings':
  return qualification_settings(t,d)
 elif action=='edit_draw':
  require(t['status']=='active' and t['rounds'] and not t.get('postseason') and not t.get('qualification_summary_pending'),'Белсенді раунд жоқ')
  r=t['rounds'][-1]
  require(r['confirmed'] and not r.get('editing') and d.get('number')==r['number'],'Раунд жабық немесе ескірген')
  # A legacy confirmed round already has a visible order. Preserve it.
  r.setdefault('public_order',list(range(len(r['rooms']))))
  r['editing']=True
 elif action=='redraw':
  require(qualification_access(t)['redraw'],'Тек расталмаған жеребені қайта тастауға болады')
  require(d.get('number')==t['rounds'][-1]['number'],'Раунд ескірген')
  previous=t['rounds'][:-1]
  t['rounds'][-1]=draw(dict(t,rounds=previous))
 elif action=='setup_navigate':
  require(t['status']=='setup','Турнир басталған')
  require(d.get('stage') in ('settings','registration','start'),'Бөлім табылмады')
  if 'allow_bye' in d:
   require(type(d['allow_bye']) is bool,'Автожеңіс параметрі қате')
   t['allow_bye']=d['allow_bye']
  t.update(setup_stage=d['stage'])
  t.pop('return_to_start',None)
 elif action=='finish_registration':
  require(t['status']=='setup','Турнир басталған')
  require(t.get('setup_stage')=='registration' or ('setup_stage' not in t and t['step']>=2),'Алдымен баптауларды сақтаңыз')
  t['allow_bye']=bool(d.get('allow_bye')); ready(t)
  t.update(registration_complete=True,setup_stage='start',step=5)
 elif action=='setup_back':
  require(t['status']=='setup','Баптау аяқталған')
  t.pop('return_to_start',None)
  t.update(setup_stage='registration' if (t.get('setup_stage')=='start' or ('setup_stage' not in t and t['step']==5)) else 'settings',registration_complete=False)
 elif action=='setup':
  require(t['status']=='setup','Баптау аяқталған')
  step=int(d['step']); require(0<=step<=4 and step==t['step'],'Қадам қате')
  if step==0:
   t.update(score_limits(t,d))
   require(d['name'].strip() and d['format'] in ('APF','BPF'),'Атау мен форматты енгізіңіз'); t.update(name=d['name'].strip(),format=d['format'],playoff=bool(d.get('playoff')))
  elif step==1: require(isinstance(d['count'],int) and 1<=d['count']<=30,'Раунд саны: 1–30'); t['count']=d['count']
  elif step==2:
   require(len(t['teams'])>=2,'Кемінде екі фракция қажет'); require(t['format']!='BPF' or (len(t['teams'])>=4 and len(t['teams'])%4==0),'БПФ құрамы төртке бөлінуі керек'); t['allow_bye']=bool(d.get('allow_bye')); require(t['format']!='APF' or len(t['teams'])%2==0 or t['allow_bye'],'Автожеңісті растаңыз')
  elif step==3:
   require(d['high'] in ['none','previous','all'],'High/Low режимі қате'); require(all(isinstance(n,int) and 2<=n<=t['count'] for n in d.get('high_rounds',[])),'Раунд таңдауы қате'); t.update(high='none' if d['high']=='previous' and not d.get('high_rounds') else d['high'],high_rounds=d.get('high_rounds',[]))
  elif step==4: ready(t)
  t['step']=step+1
 elif action=='back': require(t['status']=='setup','Баптау аяқталған'); t['step']=max(0,t['step']-1)
 elif action=='import_teams':
  require(not qualification_access(t)['locked'],'Турнир басталған')
  text=d.get('text'); require(isinstance(text,str),'Мәтінді енгізіңіз')
  pending=[]; names={x['name'] for x in t['teams']}
  for n,line in enumerate(text.splitlines(),1):
   if not line.strip(): continue
   cells=[v.strip() for v in line.split('|')]
   if cells in [['Фракция атауы','Клуб','Бірінші спикер','Екінші спикер','Клэш'],['Фракция атауы','Клуб','Бірінші спикер','Екінші спикер']]: continue
   require(len(cells) in (4,5),f'{n}-жолда 4 немесе 5 баған болуы керек')
   for i,label in enumerate(['фракция атауы','клуб','бірінші спикер','екінші спикер']): require(cells[i],f'{n}-жолда {label} көрсетілмеген')
   require(cells[0] not in names,f'{n}-жолда фракция қайталанады')
   names.add(cells[0]); pending.append(dict(name=cells[0],club=cells[1],speaker1=cells[2],speaker2=cells[3],clashes=cells[4] if len(cells)==5 else ''))
  require(pending,'Кемінде бір фракция енгізіңіз')
  for item in pending: mutate(t,'team',item)
 elif action=='team':
  access=qualification_access(t)
  existing=next((x for x in t['teams'] if x['id']==d.get('id')),None)
  require(d.get('id') is None or existing is not None,'Фракция табылмады')
  require(not access['locked'] or (access['edit'] and existing),'Фракциялар саны бекітілген')
  require(all(isinstance(d.get(k),str) and d[k].strip() for k in ('name','speaker1','speaker2')),'Барлық өрісті толтырыңыз')
  clashes=d.get('clashes',(existing or {}).get('clashes',''))
  require(isinstance(clashes,str),'Клэш есімдерін мәтінмен енгізіңіз')
  names=[d['speaker1'].strip(),d['speaker2'].strip()]
  if existing is None:
   existing={'id':secrets.randbelow(10**12)}
   t['teams'].append(existing)
  # Keep existing speaker identities and any historical roster entries.
  for slot,name in zip(existing.get('roster',[]),names):
   slot[-1]['name']=name
  existing.update(name=d['name'].strip(),club=str(d.get('club') or '').strip(),speakers=names,clashes=clashes.strip())
  if not access['locked']:
   t['teams'].remove(existing)
   t['teams'].append(existing)
  ensure_club_emojis(t)
 elif action=='delete_team':
  require(not qualification_access(t)['locked'],'Турнир басталған: фракцияны жоюға болмайды')
  require(any(x['id']==d.get('id') for x in t['teams']),'Фракция осы турнирден табылмады')
  t['teams']=[x for x in t['teams'] if x['id']!=d['id']]
 elif action=='judge':
  require(isinstance(d.get('name'),str) and d['name'].strip(),'Төрешінің атын енгізіңіз')
  judge=next((j for j in t['judges'] if j['id']==d.get('id')),None)
  require(d.get('id') is None or judge is not None,'Төреші табылмады')
  require(not any(j is not judge and normalized_name(j['name'])==normalized_name(d['name']) for j in t['judges']),'Бұл төреші бұрын тіркелген')
  entries=(judge or {}).get('team_clashes',[])
  clashes=clash_fields(t,d.get('clashes',','.join(x['name'] for x in entries)),entries)
  if judge is None:
   judge={'id':secrets.randbelow(10**12)}
   t['judges'].append(judge)
  judge.update(name=d['name'].strip(),team_clashes=clashes)
 elif action=='import_judges':
  preview=judge_preview(t,d.get('text'))
  require(not preview['errors'],'; '.join(preview['errors']))
  require(preview['count'],'Жаңа төреші табылмады')
  t['judges'].extend(dict(id=secrets.randbelow(10**12),name=row['name'],team_clashes=row['team_clashes'])
                    for row in preview['rows'] if not row['status'])
 elif action=='delete_judge':
  require(not any(d['id'] in room['judges'] for section in t.get('postseason',{}).get('sections',{}).values()
                  for stage in section['rounds'] if not stage['confirmed'] for room in stage['rooms']),
          'Алдымен төрешіні плей-офф румынан босатыңыз')
  require(t['status']=='setup' or len(t['judges'])-1>=minimum(t),'Төреші саны минимумнан төмен болады'); t['judges']=[x for x in t['judges'] if x['id']!=d['id']]
  for r in t['rounds']:
   if not r['confirmed'] or r.get('editing'):
    for room in r['rooms']: room['judges']=[j for j in room['judges'] if j!=d['id']]
 elif action=='start':
  stage=t.get('setup_stage')
  require(t['status']=='setup' and (stage=='start' or (stage is None and t['step']==5)),'Дайындық бетін ашыңыз')
  require(t['name'].strip(),'Турнир атауын баптауларда енгізіңіз')
  ready(t)
  t['status']='active'
  t['rounds'].append(draw(t))
 elif action in ['draft','confirm']:
  editing=bool(t['rounds'] and t['rounds'][-1].get('editing') and t['status']=='active' and not t.get('postseason') and not t.get('qualification_summary_pending'))
  require((editing or t.get('playoff_result') or qualification_access(t)['redraw']) and t['rounds'],'Белсенді жеребе жоқ')
  r=t['rounds'][-1]; require((editing or not r['confirmed']) and d['number']==r['number'],'Раунд бұрын расталған немесе ескірген'); rooms=d['rooms']; size=len(POSITIONS[t['format']]); require(len(rooms)==minimum(t),'Рум саны қате')
  ids=[i for room in rooms for i in room['teams']]; require(sorted(ids)==sorted(x['id'] for x in t['teams'] if x['id']!=r['bye']) and all(len(x['teams'])==size for x in rooms),'Позициялар толық емес немесе фракция қайталанған')
  judges=[i for room in rooms for i in room['judges']]; require(len(set(judges))==len(judges) and set(judges)<=set(x['id'] for x in t['judges']),'Төреші қайталанған немесе табылмады'); require(all(str(x['cabinet']).strip() for x in rooms),'Кабинетті енгізіңіз')
  if action=='confirm': require(all(x['judges'] for x in rooms),'Әр румға төреші тағайындаңыз')
  if not t.get('playoff_result'): check_rooms(t,r,rooms,action=='confirm')
  r['rooms']=rooms
  if action=='confirm':
   if not t.get('playoff_result'): public_order(r)
   r.pop('editing',None)
   r['confirmed']=True
   r['judge_names']={str(x['id']):x['name'] for x in t['judges']}
 elif action in ('result','correct_result'):
  correcting=action=='correct_result'
  if correcting:
   n=d.get('number')
   require(not t.get('playoff_result') and not t.get('postseason',{}).get('direct')
           and type(n) is int and 1<=n<=len(t['rounds'])
           and (n<len(t['rounds']) or t['status']=='results' or t.get('qualification_summary_pending')),
           'Өткен іріктеу раундын таңдаңыз')
   r=t['rounds'][n-1]
   require(str(d['room']) in r['results'],'Сақталған нәтиже жоқ')
   limits=r.get('limits',t)
  else:
   require(t['status']=='active' and t['rounds'] and not t.get('qualification_summary_pending')
           and (t.get('playoff_result') or not t.get('postseason')),'Раунд нәтижелері құлыпталған')
   r=t['rounds'][-1]
   limits=t
  require(r['confirmed'] and not r.get('editing') and r['number']==d['number'],'Раунд нәтижелері құлыпталған')
  key=str(d['room'])
  require(key in {str(i) for i in range(len(r['rooms']))} or (key=='bye' and r['bye'] is not None),'Рум табылмады')
  ids=[r['bye']] if key=='bye' else r['rooms'][int(key)]['teams']
  values=d['values']
  require(set(values)==set(map(str,ids)),'Фракциялар сәйкес емес')
  ranks=[]; normalized={}
  for id_,v in values.items():
   if t.get('playoff_result'):
    require(type(v.get('rank')) is int,'Рангті таңдаңыз')
    ranks.append(v['rank'])
    normalized[id_]=dict(rank=v['rank'])
    continue
   scores=v.get('scores')
   require(isinstance(scores,list) and len(scores)==2,'Спикер балдарын санмен енгізіңіз')
   require(type(v.get('rank')) is int,'Рангті таңдаңыз')
   ranks.append(v['rank'])
   old=r['results'].get(key,{}).get(id_,{}).get('scores',[None,None])
   normalized[id_]=dict(rank=v['rank'],scores=[result_score(score,before,limits.get('score_min',0),limits.get('score_max'))
                                              for score,before in zip(scores,old)])
  require(ranks==[1] if key=='bye' else sorted(ranks)==([1,2] if t['format']!='BPF' else [1,2,3,4]),
          'Жеңімпазды таңдаңыз немесе 1–4 рангтерін қайталамай енгізіңіз')
  r['results'][key]=normalized
 elif action=='random_results':
  require(t['status']=='active' and t['rounds'] and (t.get('playoff_result') or not t.get('postseason')),'Белсенді раунд жоқ')
  r=t['rounds'][-1]
  require(r['confirmed'] and not r.get('editing') and d['number']==r['number'],'Жеребені растаңыз немесе бетті жаңартыңыз')
  groups={str(i):room['teams'] for i,room in enumerate(r['rooms'])}
  if r['bye'] is not None: groups['bye']=[r['bye']]
  pending = {key: ids for key, ids in groups.items() if key not in r['results']}
  bounds = random_score_bounds(t) if pending and not t.get('playoff_result') else None
  for key,ids in pending.items():
   ranks=random.sample(range(1,len(ids)+1),len(ids))
   values={str(i):dict(rank=rank) for i,rank in zip(ids,ranks)}
   if bounds is not None:
    for value in values.values():
     value['scores']=[random_speaker_score(bounds) for _ in range(2)]
   mutate(t,'result',dict(number=r['number'],room=key,values=values))
  return len(pending)
 elif action=='next':
  require(t['status']=='active' and not t.get('postseason'),'Іріктеу аяқталған')
  r=t['rounds'][-1]; require(d['number']==r['number'],'Келесі раунд бұрын жасалған'); require(r['confirmed'] and not r.get('editing') and complete(r),'Барлық нәтижені сақтаңыз')
  r.setdefault('limits',round_limits(t))
  if len(t['rounds'])==t['count']:
   t['status']='results'
   t.pop('qualification_summary_pending',None)
  else: t['rounds'].append(draw(t))
 elif action=='playoff': require(t['status']=='results','Іріктеу аяқталмаған'); t['playoff_done']=bool(d.get('done'))
 else: raise ValueError('Белгісіз әрекет')
 if action in ['team','delete_team','judge','delete_judge','import_judges'] and t['status']=='setup' and 'setup_stage' in t:
  t['registration_complete']=False
  if t['setup_stage']=='start': t.update(setup_stage='registration',step=2)
 t.pop('export_token',None)

class Handler(BaseHTTPRequestHandler):
 def send(self,status,data,ctype='application/json; charset=utf-8',cookie=None):
  data=json.dumps(data,ensure_ascii=False).encode() if isinstance(data,(dict,list)) else data
  self.send_response(status); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff')
  if cookie: self.send_header('Set-Cookie',cookie)
  self.end_headers(); self.wfile.write(data)
 def do_GET(self):
  if self.path.startswith('/api/'): return self.api()
  path={'/':'index.html','/app.js':'app.js','/playoff.js':'playoff.js','/style.css':'style.css','/cat-icon.svg':'cat-icon.svg','/debate-cat.svg':'debate-cat.svg','/debate-pattern.svg':'debate-pattern.svg'}.get(self.path)
  if not path: return self.send(404,b'Not found','text/plain')
  with open(os.path.join(os.path.dirname(__file__),'static',path),'rb') as f: self.send(200,f.read(),{'html':'text/html; charset=utf-8','js':'text/javascript; charset=utf-8','css':'text/css; charset=utf-8','svg':'image/svg+xml'}[path.split('.')[-1]])
 def do_POST(self): self.api()
 def api(self):
  c=None
  try:
   c=connect()
   if self.command=='POST':
    require(self.headers.get('Sec-Fetch-Site')!='cross-site','Басқа сайттан сұраныс қабылданбайды')
    origin=self.headers.get('Origin'); require(not origin or origin in ['http://'+self.headers.get('Host',''),'https://'+self.headers.get('Host','')],'Сұраныс көзі қате')
    length=int(self.headers.get('Content-Length',0)); require(0<length<2000000,'Сұраныс көлемі қате'); d=json.loads(self.rfile.read(length))
   else: d={}
   c.execute('BEGIN IMMEDIATE')
   action=self.path.split('/')[-1]
   if action in ['login','register']:
    require(self.command=='POST','POST қажет'); login=str(d.get('login','')).strip(); p=str(d.get('password','')); require(1<=len(login)<=100 and 6<=len(p)<=256,'Логинді және кемінде 6 таңбалы парольді енгізіңіз')
    if action=='register':
     try: c.execute('INSERT INTO users(login,password) VALUES (?,?)',(login,password(p)))
     except sqlite3.IntegrityError: raise ValueError('Бұл логин тіркелген')
    user=c.execute('SELECT * FROM users WHERE login=?',(login,)).fetchone(); require(user and verify(p,user['password']),'Логин немесе пароль қате'); token=secrets.token_urlsafe(32); c.execute('INSERT INTO sessions VALUES (?,?,?)',(token,user['id'],time.time()+604800)); c.commit(); return self.send(200,{'ok':True},cookie=f'session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=604800')
   cookies=SimpleCookie(self.headers.get('Cookie','')); token=cookies['session'].value if 'session' in cookies else ''; session=c.execute('SELECT * FROM sessions WHERE token=? AND expires>?',(token,time.time())).fetchone()
   if not session: c.rollback(); return self.send(401,{'error':'Аккаунтқа кіріңіз'})
   uid=session['user']; user=c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone(); row=c.execute('SELECT data FROM tournaments WHERE user=?',(uid,)).fetchone(); t=json.loads(row['data']) if row else None
   if t is not None and ensure_club_emojis(t):
    # Display metadata is server-owned; keep the tournament revision unchanged.
    c.execute('UPDATE tournaments SET data=? WHERE user=?',(json.dumps(t),uid))
   if action=='state':
    public={k:v for k,v in t.items() if k not in ('finish_grant','export_token')} if t else None
    c.commit(); return self.send(200,{'login':user['login'],'tournament':public,'rankings':rankings(t) if t else None,'setup_api_version':SETUP_API_VERSION,'qualification':qualification_access(t) if t else None})
   require(self.command=='POST','POST қажет')
   if action=='logout': c.execute('DELETE FROM sessions WHERE token=?',(token,)); c.commit(); return self.send(200,{'ok':True},cookie='session=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict')
   if action=='create':
    require(t is None,'Аккаунтта турнир бар'); t={'name':'','format':'APF','status':'setup','step':0,'count':3,'teams':[],'judges':[],'rounds':[],'high':'none','high_rounds':[],'playoff':False,'club_emojis':{},'revision':0}; require(d.get('mode','qualification') in ('qualification','playoff'),'Турнир түрін таңдаңыз')
    if d.get('mode')=='playoff':
     from playoff import open_playoff
     open_playoff(t,direct=True)
    c.execute('INSERT INTO tournaments VALUES (?,?)',(uid,json.dumps(t)))
   else:
    require(t is not None,'Турнир жоқ'); require(d.get('revision')==t['revision'],'Деректер өзгерген. Бетті жаңартып, қайталаңыз.')
    if action=='judge_preview':
     preview=judge_preview(t,d.get('text'))
     c.commit()
     return self.send(200,preview)
    if action=='ratings_export':
     from playoff import finish_ready
     require(t['status']=='results' or finish_ready(t),'Нәтижелер әлі дайын емес')
     binary=export(t)
     c.commit()
     return self.send(200,{'file':base64.b64encode(binary).decode()})
    if action in ('finish_authorize','finish_export','finish'):
     from playoff import finish_ready
     require(finish_ready(t),'Турнир аяқтауға дайын емес')
     session_id=hashlib.sha256(token.encode()).hexdigest()
     if action=='finish_authorize':
      require(verify(str(d.get('password','')),user['password']),'Пароль қате')
      grant=dict(token=secrets.token_urlsafe(32),session=session_id,expires=time.time()+600,exported=False)
      response={'token':grant['token']}
     else:
      grant=t.get('finish_grant',{})
      supplied=d.get('token')
      require(isinstance(supplied,str) and supplied.isascii() and grant.get('session')==session_id
              and grant.get('expires',0)>time.time() and secrets.compare_digest(supplied,grant.get('token','')),
              'Турнирді аяқтау үшін парольді қайта растаңыз')
      if action=='finish':
       require(d.get('choice')=='delete' or (d.get('choice')=='download' and grant['exported']),
               'Аяқтау әрекетін таңдаңыз. Жүктеу үшін файл алдымен дайын болуы керек.')
       c.execute('DELETE FROM tournaments WHERE user=?',(uid,))
       c.commit()
       return self.send(200,{'ok':True})
      response={'file':base64.b64encode(export(t)).decode()}
      grant['exported']=True
     t['finish_grant']=grant
     c.execute('UPDATE tournaments SET data=? WHERE user=?',(json.dumps(t),uid))
     c.commit()
     return self.send(200,response)
    if action.startswith('po_'):
     from playoff import operate
     result=operate(t,action,d)
    else: result=mutate(t,action,d)
    bind_judge_clashes(t)
    t.pop('export_token',None)
    t.pop('finish_grant',None)
    t['revision']+=1; c.execute('UPDATE tournaments SET data=? WHERE user=?',(json.dumps(t),uid))
   c.commit(); self.send(200,{'ok':True,'revision':t['revision'],**({'filled':result} if action in ('random_results','po_random_results') else result if action=='settings' else {})})
  except (ValueError,KeyError,IndexError,TypeError) as e:
   if c: c.rollback()
   self.send(400,{'error':str(e)})
  except Exception as e:
   if c: c.rollback()
   print(type(e).__name__); self.send(500,{'error':'Сервер қатесі. Деректер сақталды, қайта көріңіз.'})
  finally:
   if c: c.close()
if __name__=='__main__':
 port = int(os.environ.get('PORT', 8000))
 try:
  server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
 except OSError as error:
  if error.errno != EADDRINUSE:
   raise
  sys.exit(f'{port} порты бос емес. Алдыңғы серверді тоқтатыңыз немесе PORT арқылы басқа порт таңдаңыз.')
 with server:
  connect().close()
  print(f'Сайт: http://127.0.0.1:{server.server_port}', flush=True)
  try:
   server.serve_forever()
  except KeyboardInterrupt:
   pass
