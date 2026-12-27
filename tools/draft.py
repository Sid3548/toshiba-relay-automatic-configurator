"""Evidence and draft construction for GR-200 controller exports."""
import csv
import re
from collections import defaultdict
from check_bi import key

ID = re.compile(r'\b[0-9A-F]{16}\b')
PHASE = re.compile(r'R/Y/B|RYB')
SPARE = 'SPARE'


def meaning(text):
    t = text.upper().replace('_', ' ').replace('L0W','LOW')
    if not t.strip() or re.fullmatch(r'#\d+ B[IO]\d+|SPARE', t):
        return SPARE
    t = re.sub(r'^(?:\d+KV )?HV GCB OPEN$', 'HV GCB OPEN',t.strip())
    t = re.sub(r'\bOPTD\b','OPT',t)
    t = t.replace('OLTCMOG','OLTC MOG').replace('SUDDEN PRESSURE','SPRD')
    t = re.sub(r'\bAIRCEL\b','AIRCELL',t)
    t = re.sub(r'\bFIRE V\b','FIRE VALVE',t)
    t = re.sub(r'\b(?:ALM|AL)\b','ALARM',t)
    if 'MOG' in t:
        t = re.sub(r'\b(?:LOW|L) (?:LEVEL|LVL|LV)\b','L LV',t)
        t = re.sub(r'\b(?:HIGH|H) (?:LEVEL|LVL|LV)\b','H LV',t)
        t = re.sub(r' A$',' ALARM',t.replace('TANK','TNK'))
    t = re.sub(r'\bDIFF PROTN (?:OPERATED|OPT)\b','DIFF OPT',t)
    t = re.sub(r'^BUCH (?:TR )?OPT(?: NIFPS)?$', 'BUCH OPT', t)
    t = re.sub(r'^PRV OPT NIFPS$', 'PRV OPT', t)
    t = re.sub(r'\bCB\b', 'GCB', t)
    t = re.sub(r'\bSPR CH(?:RG)?(?:ED|D)?\b', 'SPRING CHARGED', t)
    t = re.sub(r'\bMCB TR\b', 'MCB TRIP', t)
    t = re.sub(r'\bHES\b', 'ES', t)
    t = re.sub(r'\bTIME SYN\b','TIME SYNC',t)
    t = re.sub(r'\b(?:TO|FOR) ', '', t)
    t = re.sub(r'\bREMOTE\b','REM',t)
    t = re.sub(r'\bCLOS(?:ED|ING)\b|\bCLS\b','CLOSE',t)
    t = re.sub(r'\bOPN\b','OPEN',t)
    t = re.sub(r'\bQ0+(\d+)\b',r'Q\1',t)
    if 'RESET' in t or 'RST' in t:
        relay = re.search(r'(?:86|96)-\d+', t)
        if relay:
            return 'RESET '+relay[0]
    if re.search(r'\d-\d+', t) and re.search(r'GAS|ZONE|^Z |^L\d ', t):
        zone = re.search(r'(\d-\d+)\s*([RYB/]*)',t)
        lvl = re.search(r'LVL-?(\d)|^L(\d)',t)
        prefix = 'L'+(lvl[1] or lvl[2]) if lvl else 'Z'
        return prefix+' '+zone[1]+PHASE.sub('',zone[2])
    if 'GCB' in t and 'REM' in t and 'CLOSE' in t and 'Q' not in t:
        t='Q0 '+t
    q = re.search(r'\bQ\d+\b',t)
    state = re.search(r'\b(OPEN|CLOSE|CL|OP|O)\b',t)
    if q and state:
        phase = re.search(r'\b([RYB])(?:-?PH)?\b',PHASE.sub('',t))
        flags = (' REM' if 'REM' in t else '')+(' NEG' if '-V' in t else '')
        return q[0]+(' '+phase[1] if phase else '')+(' OPEN' if state[1][0]=='O' else ' CLOSE')+flags
    return key(t) or ' '.join(t.split())


def channel_rows(rows):
    result = {}
    led = 0
    for i,r in rows.items():
        slot = re.search(r'/Slot(\d+) ',r.path)
        ch = re.fullmatch(r'(BI|BO)(\d+)_Name',r.name)
        if slot and ch:
            result[int(slot[1]),ch[1],int(ch[2])] = i
        elif '/LED items/' in r.path and r.name=='Name':
            led += 1
            result[0,'LED',led] = i
    return result


def align(left, right):
    """Global alignment. Return matching indices only, never pair substitutions."""
    dp = [[0]*(len(right)+1) for _ in range(len(left)+1)]
    for i,a in enumerate(left,1):
        for j,b in enumerate(right,1):
            dp[i][j] = max(dp[i-1][j], dp[i][j-1],
                           dp[i-1][j-1]+(1 if a==SPARE else 5) if a==b else 0)
    i,j=len(left),len(right)
    pairs={}
    while i and j:
        if dp[i][j]==dp[i-1][j]:
            i-=1
        elif dp[i][j]==dp[i][j-1]:
            j-=1
        else:
            i-=1
            j-=1
            pairs[i]=j
    return pairs


def zone(v):
    return re.fullmatch(r'(L\d|Z) (\d)-(\d+)([RYB]*)',meaning(v))


def baseline(old,number,sister):
    result={}
    for p,v in old.items():
        if sister:
            v=re.sub(r'(?<!\d)'+re.escape(sister)+r'(?!\d)',number,v)
            if zone(v):
                v=re.sub(r'(?<!\d)'+sister[-1]+r'-(?=\d)',number[-1]+'-',v)
        result[p]=v
    return result


def bi_id(pos):
    slot,kind,n=pos
    if kind=="BO":
        return f"200B{slot:02X}{128+(n-1)%16:02X}02{n-1:02X}1113"
    return f'200B{slot:02X}{128+(n-1)%16:02X}01{n-1:02X}1110'


def index_names(names):
    index=defaultdict(list)
    for pos,name in names.items():
        if meaning(name)!=SPARE:
            index[pos[1],meaning(name)].append(pos)
    return index


def references(old,new):
    before,after=index_names(old),index_names(new)
    moves={}
    for p,v in old.items():
        k=(p[1],meaning(v))
        if p[1] in ('BI','BO') and meaning(new[p])!=k[1]:
            moves[bi_id(p)]=bi_id(after[k][0]) if len(before[k])==len(after[k])==1 else bi_id(p)
    return moves


KEPT="Wiring kept from similar relay; confirm it fits this signal"


def wiring(rows,channels,old,new):
    by_line={v:k for k,v in channels.items()}
    links=defaultdict(dict)
    pos=None
    for i,r in rows.items():
        if i in by_line:
            pos=by_line[i]
        elif pos and (re.fullmatch(r'BI\d+_CPL',r.name) or r.name.startswith('Input signal') or r.name in
                      ('INVERSE-SW','LOGIC-SW','TIMER-SW') or r.name.endswith(' Timer')) and r.path==rows[channels[pos]].path:
            links[pos]['CPL' if r.name.endswith('_CPL') else r.name]=r
    index=index_names(old)
    result={}
    for p,group in links.items():
        match=index[p[1],meaning(new[p])]
        same=meaning(new[p])==meaning(old[p])
        for field,r in group.items():
            setting=not field.startswith('Input signal')
            if setting and same:
                continue
            if same and meaning(new[p])!=SPARE:
                value,reason=r.value,'Inherited from sister, check'
            elif len(match)==1 and field in links[match[0]]:
                value,reason=links[match[0]][field].value,'Unique sister output '+str(match[0])
            else:
                if setting:
                    candidates=match or [q for q in links if q[1]==p[1]]
                    if not any(field in links[q] and links[q][field].value!=r.value for q in candidates):
                        continue
                value,reason=r.value,KEPT
            if r.value and not value:
                value,reason=r.value,KEPT
            if r.value or value:
                result[r[:3]]=(value,p,reason)
    return result


def section(path,device):
    if not path:
        return
    with path.open(encoding='utf-8-sig',newline='') as f:
        active=False
        for row in csv.reader(f):
            if len(row)>1 and row[1]=='StartIED':
                active=row[-1]==device
            elif active and row:
                yield row


def inspect_logic(rows,old,interlock,goose,device):
    notes=[]
    values={r.name:r.value for r in rows.values()}
    positions={r.id[:12]:r.name[:-3] for r in rows.values() if re.fullmatch(r'DP(?:OS|SY)\d+-EN',r.name)}
    contacts={bi_id(p):meaning(v) for p,v in old.items() if p[1]=='BI'}
    for r in rows.values():
        m=re.fullmatch(r'(DP(?:OS|SY)\d+)([ABC])-N(OP|CL)SG',r.name)
        if not m or values.get(m[1]+'-EN')!='On':
            continue
        dev=values.get(m[1]+'-DEVNAME','')
        if not r.value and m[2]!='A':
            continue
        state=' CLOSE' if m[3]=='OP' else ' OPEN'
        expected=meaning(dev+state)
        got=contacts.get(r.value,'unknown')
        if got!=expected and got!=expected.replace(state,' '+'RYB'['ABC'.index(m[2])]+state):
            notes.append(f'{r.name} expects {expected}, found {got}. Verify contact.')
    subs={r[0] for r in section(goose,device)}
    expressions=list(section(interlock,device))
    if not expressions:
        notes.append('No matching interlock export. Permissions unchecked.')
    if not subs:
        notes.append('No matching GOOSE subscriptions. Check network signals.')
    for row in expressions:
        if len(row)!=3:
            continue
        name,action,expr=row
        if expr.strip() in ('1','TRUE','1000018000011220'):
            notes.append(f'{name} {action}: possible constant permission. Verify signal definition.')
        for ref in ID.findall(expr):
            element=positions.get(ref[:12])
            if element and values[element+'-EN']!='On':
                notes.append(f'{name} uses disabled {element}')
            if ref.startswith('2100') and ref not in subs:
                notes.append(f'{name} uses unsubscribed network input {ref}')
    return notes

def function(label):
    """Expand common export abbreviations for placement. Scoring stays independent."""
    t=' '.join(label.upper().split()).strip(' .')
    if t.startswith(('DS/ES/HES','DSESHES')):
        return 'DS/ES MOTOR SUPPLY' if re.search(r'\bM(?:OTOR)?\b',t) else 'DS/ES CONTROL SUPPLY'
    t=t.replace('SF6 GAS LOW PRESSURE','SF6').replace('CSPL F','SUPPLY FAIL')
    t=t.replace('DC S1/2 M TRIP','DC SOURCE-1/2 MCB TRIP')
    t=re.sub(r'^(?:FOR )?REMOTE CLOSING','Q0 REM CLOSE',t)
    t=re.sub(r'^TRAFO(\d+) CONTROL DC FAIL',r'TR\1 CTR DC FL',t)
    t=re.sub(r'^DC(\d) CTRL MCB',r'DC-\1 MCB',t)
    t=re.sub(r'\b86(\d\d)\b',r'86-\1',t)
    t=t.replace('LEVEL-', 'LVL-').replace('DIFFERENTIAL PROTECTION','DIFF PROTN')
    t=t.replace('OPERATED','OPT').replace('BUCH TRIP','BUCH TR')
    t=t.replace('CLSING','CLOSING').replace('(-VE BREAKING)','-VE').replace('(+VE)','')
    t=re.sub(r'\b(?:G?CB|Q0)?\s*(?:REMOTE|REM) (?:CLOSING|CLOSE|CL)?\s*(?:\(?-V.*)?$',
             lambda m:'Q0 REM CLOSE'+(' -VE' if '-V' in m[0] else ''),t.strip())
    t=re.sub(r'(?:FOR )?REM(?:OTE)? TR(?:IP)? TC-?', 'REM TR TC',t)
    t=re.sub(r'\bBUS\s*PT','BUS PT',t)
    t=re.sub(r'\b(?:DSELE|DESEL\w*)\b','DESELECT',t)
    t=re.sub(r'\bSELEC\w*\b','SELECT',t)
    t=t.replace('INTERLOCK','ILK').replace('INKL','ILK')
    t=re.sub(r'\bSF6 (?:TRIP TO|TR?) DT','SF6 TR DT',t)
    t=re.sub(r'\bAR (?:CL|CLOSING)\b','AR CLOSE',t).replace('(-VE)','-VE')
    return meaning(t)


def short_name(s,limit):
    s=re.sub(r'(\d+V AC) SUPPLY FAIL',r'\1 FAIL',s)
    s=s.upper().replace('(-VE BREAKING)','-VE').replace('(-VE)','-VE')
    if m:=re.search(r'\bDC\s*(?:SOURCE)?\s*-?\s*(II|I|[12])\b',s):
        source={'I':'1','II':'2'}.get(m[1],m[1])
        s='DC-'+source+' '+s[m.end():].strip().replace('CONTROL SUPPLY MCB','MCB').replace('CONTROL SUPPLY','CTR SP')
    if m:=zone(s.replace('LEVEL-','LVL-')):
        action=' '.join(v for k,v in [('TRIP','TR'),('ALARM','AL')] if k in s)
        if action=='TR AL': action='TR&AL'
        phase=m[4] or 'RYB'
        name=f'{m[1]} {action} {m[2]}-{m[3]}'
        for tail in ('/'.join(phase),phase):
            if len(name+tail)<=limit: return name+tail
        return f'{m[1]}{action} {m[2]}-{m[3]}{phase}' if len(name+phase)-1<=limit else ''
    s=re.sub(r'(\d+)KV (LV\d*) VCB OPEN',r'\1KV\2VCB OPN',s)
    s=re.sub(r'GCB TRIP-(\d+) CONTROL SUPPLY FAIL\.?',r'GCB TR\1 SP FL',s)
    s=s.replace('OPERATION EXCESS TIME','OPEXT').replace('DIFFERENTIAL','DIFF').replace(' PANEL','')
    s=re.sub(r'CONTROL SUPPLY\s+FAIL','SPF',s).replace('MOTOR SPF','M SPF')
    s=s.replace('CLOSING','CLOSE').replace('FOR REMOTE','REM')
    s=' '.join(s.upper().replace(',',' ').split())
    for a,b in [('ANNUNCIATOR','ANN'),('ANNUCIATOR','ANN'),('URGENT','URG'),('NORMAL','NORM'),('SOURCE','S'),('SELECTOR',''),('OPERATED','OPT'),('RELAY','RLY'),('CONTROL','CTR'),('SUPPLY','SPLY'),
                ('FAILURE','FAIL'),('ALARM','AL'),('TRIP','TR'),('UNHEALTHY','UNHLTY'),
                ('REMOTE','REM'),('SPRING','SPR'),('DISCHARGED','DISCH'),('SIGNAL','SIG'),
                ('PRESSURE','PRES'),('SELECTOR','SEL'),('SWITCH','SW'),('FAIL','FL')]:
        if len(s)<=limit:
            break
        s=re.sub(r'\b'+a+r'\b',b,s)
    if len(s)>limit:
        s=re.sub(r'\b(?:TO|FOR|SIG|RLY) ','',s)
    if len(s)>limit:
        s=' '.join(w if w in ('TR','AL','-VE','CLOSE','OPEN') else re.sub(r'(?<=[A-Z])[AEIOU]','',w) for w in s.split())
    s=' '.join(s.split())
    return s if len(s)<=limit else ''
