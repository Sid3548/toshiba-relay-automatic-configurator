"""Combine wiring-sheet signals with a similar device's labels.
wires, sister: {(slot,kind,channel): text}. Returns {pos: (label, tier, reason)}, displaced."""
import re
SPARE='SPARE'
SUB=[(r'L0W','LOW'),(r'LOW GAS PRESSURE (?:LVL|LEVEL)-?(\d) (?:GCB TRIP & )?ALARM ?',r'L\1 AL '),(r'TRAFO-?(\d)|\bTR(\d)\b',lambda m:'XFMR'),(r'INTERLOCK|INTLCK|INKL','ILK'),(r'& 86-(?:11|22) ',''),(r'SF6 GAS LOW PRESSURE(?: TO)? TRIP','SF6 TR'),(r'SF6 T\b','SF6 TR'),(r'CL?S?S?-VE','CLOSE NEG'),(r'AIRCELL?','AIRCEL'),(r'SUDDEN PRESSURE|SUDDEN PR\b|SPRD','SPRD'),(r'TANK|\bTNK\b',' '),(r'OLTC ?MOG','OLTC MOG'),(r'LEVEL|LVL|\bLV(?= A\b)',' '),(r'(?<=MOG )L\b','LOW'),(r'(?<=MOG )(?:H|HGH)\b','HIGH'),(r'VALVE|\bVL\b|(?<=FIRE )V\b',' '),(r'DIFFERENTIAL PROTECTION|DIFF PROTN','DIFF'),(r'86-?(11|22)',r'86-\1'),(r'DSESHES (?:CT ?SPF|CTSP F|SPL FL|SPLY F)','DSESHES CTRL SUPPLY FAIL'),(r'DSESHES M (?:CSPF|SPLF|SP F)','DSESHES MOTOR CTRL SUPPLY FAIL'),(r'CTR SP FL|CSPLY FL|CTR SPLY F','CTRL SUPPLY FAIL'),(r'MCB (?:TRIP|TRP|TR|FAIL|F|T)\b','MCBT'),(r'CTMCB T\b','MCBT'),(r'M TRIP','MCBT'),(r'L3 GCB ?T&A ?(\d)',r'L3 AL N-\1'),(r'L3 ?T_A|L3Q0 TA','L3 AL'),(r'\bL(\d) A\b',r'L\1 AL'),
(r'LOW GAS PRESSURE ZONE TRIP|ZONE TRIP|Z TRP?\b','ZTR '),(r'SPRING CHARGING INCOMPLETE ?\+ ?MOTOR EXCESS RUN|SPCHIN\+MEXR?','SPCHIN'),
(r'ANNUCIATOR|ANNUNCIATOR','ANN'),(r'EMERGENCY','EM'),(r'SELECTOR SWITCH|SEL SW|\bSW\b|\bIN (?=L\b|R\b|N\b|REM|NORM)',' '),(r'\bLOCAL\b','L'),(r'\bREM(?:OTE)?\b','R'),(r'\bNORM(?:AL)?\b','N'),
(r'OPERATION EXCESS TIME|OP EX TYM|OPEX TYM','OPEXT'),(r'DS/?ES/?HES','DSESHES'),(r'DS/?ES\b','DSES'),(r'THERMAL OVERLOAD|TH OL','THOL'),(r'POLE DISCREPANCY|POLE DISCR','POLED'),
(r'SPR(?:I)?NG (?:DIS)?CH(?:ARGED|R)\w*|SPR CHRGED','SPRCHR'),(r'TRIP-(\d) CONTROL SUPPLY|T-(\d) C?T?R?S?PL?Y? ?F?L?$|T-(\d) CTRSPF|TC(\d) SPLY',lambda m:'T'+next(g for g in m.groups() if g)+' SUPPLY FAIL'),
(r'\bTC-(\d)',r'TC\1'),(r'\b([RYB])-PH\b',r'\1'),(r'(\d)\(([RYB])\)',r'\1 \2'),(r'\(([RYB])-?(?:PH)?\)',r' \1 '),
(r'CONTROL|CTRL?|\bCT(?=MCB|SP)|\bC(?=SPLY)',' '),(r'SUPPLY|SPLY|SPL?F\b|SP(?= F)|\bSPF\b|SPL\b',' SUP '),(r'\bM C?SUP|MOTOR',' M '),(r'FAIL(?:URE)?|FAULTY|FLTY|FLT|\bF\b|\bFL\b',' FAIL '),
(r'SOURCE-?I\b',' S1 '),(r'SOURCE-?II\b',' S2 '),(r'SOURCE-?|\bS-?(?=\d)',' S'),(r'DC-?(\d)',r'DC S\1'),(r'220V|230V|400KV|PANEL|TRANSFORMER|\bTO\b|\bFOR\b|RELAY|\bRLY\b|TRIP(?= RELAY)|\bOF\b|\bSIGNAL\b',' '),
(r'OPERATED|OPTD|OPT|\bOP\b',' OPT '),(r'UNHEALTHY|UNHLT?H?T?Y','UNH'),(r'SUPERVISION|SUPV|SPV\.?','SPV'),(r'IN SER(?:VICE)?','INSER'),(r'RECEIVED?|\bREC\b','REC'),(r'CH-?II\b','CH2'),(r'CH-?I\b','CH1'),(r'CH-','CH'),
(r'CLOS(?:E|ING)|\bCLS\b|CLSING|\bCL\b|\bOPN\b',lambda m:'OPEN' if m[0]=='OPN' else 'CLOSE'),(r'\(?-VE\)?(?: BR(?:EAKIN)?G?)?\)?|-V BR','NEG'),(r'\(\+VE\)',''),(r'DESEL\w*|DSELE\w*','DESEL'),(r'SELEC\w*','SEL'),
(r'\bQ0?0\b|\bCB\b|\bGCB\b','GCB'),(r'\bQ0(?=\d)','Q'),(r'BUS ?PT|BUS-?(?=\d VT)','BUSPT'),(r'ALARM|\bALM?\b|\bA\b|\bAL\b','AL'),(r'\bTRIP\b|\bTR\b|\bTRP\b|\bT\b','TR'),(r'\b(DS|ES|HES)\b',' ')]
def sig(text,bay=None):
    t=(text or '').upper().strip()
    if not t or t.startswith('#') or 'SPARE' in t: return SPARE
    t=re.sub(r'(\d)-?(\d+)\s*\(?R/?Y/?B\)?',r'\1-\2',t); t=t.replace('(R/Y/B)',' RYB ')
    for a,b in SUB: t=re.sub(a,b,t)
    if bay: t=re.sub(r'\b[%s]-(?=\d)'%bay,'N-',t)
    return ' '.join(sorted(set(re.findall(r'[A-Z]+\d*(?:-\d+)*|\d+(?:-\d+)*',t))))
PH=re.compile(r'\(R/Y/B\)')
def critical(text):
    t=re.sub(r'(?<=\d)(?=[RYB](?:/|YB|\b))',' ',text.upper())
    t=re.sub(r'\bRYB\b','R/Y/B',t)
    t=re.sub(r'\b(?:CHR|CHRGED|CHRG)\b','CHARGED',t)
    t=re.sub(r'\bDISCH(?:RGED|R)?\b','DISCHARGED',t)
    t=re.sub(r'\bUNHL\w*','UNHEALTHY',t)
    t=re.sub(r'\bDESEL\w*','DESELECT',t)
    t=re.sub(r'\bSEL(?:ECTED)?\b','SELECT',t)
    t=re.sub(r'\b(ENABLE|DISABLE)D\b',r'\1',t)
    t=re.sub(r'\b(?:FL|FAILURE)\b','FAIL',t)
    t=re.sub(r'\bL0W\b','LOW',t)
    t=re.sub(r'\b(L\d|LV|MOG) A\b',r'\1 ALARM',t)
    t=re.sub(r'\bMOG L\b','MOG LOW',t)
    t=re.sub(r'\bMOG (?:H|HGH)\b','MOG HIGH',t)
    t=re.sub(r'\bLOW GAS PRESSURE (?=LVL|LEVEL|ZONE)','',t)
    fields={
        'charge':r'\b(?:CHARGED|DISCHARGED)\b',
        'health':r'\b(?:HEALTHY|UNHEALTHY)\b',
        'selection':r'\b(?:SELECT|DESELECT)\b',
        'power':r'\b(?:ON|OFF)\b',
        'state':r'\b(?:IN|OUT)\b',
        'limit':r'\b(?:HIGH|LOW)\b',
        'failure':r'\b(?:FAIL|OK)\b',
        'enable':r'\b(?:ENABLE|DISABLE)\b',
        'polarity':r'[+-]VE\b',
        'switch':r'\b(?:HES|DS|ES)\b',
        'transformer':r'\b(?:(?:TRAFO|TRANSFORMER)[ -]?|TR-?)(\d+)\b',
        'relay':r'\b(?:86|96)(?:[ -]?\d+)?\b',
        'voltage':r'\b\d+(?:\.\d+)?\s*K?V\b',
        'phase':r'\b([RYB])(?:-?PH)?\b',
        'zone':r'(?<![\d-])\d-\d+',
        'level':r'\b(?:LEVEL|LVL|L)[ -]?(\d+)\b',
        'equipment':r'\bQ0*(\d+)\b',
        'position':r'\b(?:OPEN|OPN|CLOSE|CLOSING|CLS)\b',
        'action':r'\b(?:RESET|TRIP|TRP|TR|ALARM|ALM|AL)\b',
        'mode':r'\b(?:ABNORMAL|NORMAL|NORM|REMOTE|REM|LOCAL|LOC)\b'}
    aliases=dict(OPN='OPEN',CLS='CLOSE',CLOSING='CLOSE',TRP='TRIP',TR='TRIP',ALM='ALARM',AL='ALARM',NORM='NORMAL',REM='REMOTE',LOC='LOCAL')
    return {k:{aliases.get(x,re.sub('[ -]','',x) if k in ('relay','voltage') else x)
               for x in re.findall(pattern,t)} for k,pattern in fields.items()}


def differences(drawing,label):
    a,b=critical(drawing),critical(label)
    conflicts=[]
    missing=[]
    for k,x in a.items():
        y=b[k]
        if x==y: continue
        if k=='charge' and len(x)==len(y)==1:
            conflicts.append(f'Drawing says {next(iter(x))}, relay label says {next(iter(y))}. Confirm contact sense.')
        elif x and y:
            conflicts.append(f"{k}: {'/'.join(sorted(x))} vs {'/'.join(sorted(y))}")
        else:
            missing.append(f"{k} {'/'.join(sorted(x or y))} missing in "+('label' if x else 'drawing'))
    return conflicts,missing


def renumber(name,bay,sbay):
    return re.sub(r'(?<![\d-])'+re.escape(sbay)+r'-(?=\d+ ?\(?[RYB])',bay+'-',name,flags=re.I)


def fuse(wires,sister,bay,sbay,landed=None,origins=None):
    pos=sorted(sister); W={p:sig(wires.get(p),bay) for p in pos}; S={p:sig(sister[p],sbay) for p in pos}
    label={}                       # signature -> preferred wording
    for p in pos: label.setdefault(S[p],sister[p])
    bi=[p for p in pos if p[1]=='BI']; out={}; displaced=[]
    fixed={p for p in pos if W[p]==S[p]}
    runs=[]
    for i,p in enumerate(bi):
        if p in fixed: continue
        if runs and bi.index(runs[-1][-1])==i-1 and runs[-1][-1][0]==p[0]: runs[-1].append(p)
        else: runs.append([p])
    # one shared breaker close in the drawing, three phase closes in the similar device
    start=next((p for p in bi if PH.search((wires.get(p) or '').upper()) and 'CLOSE' in W[p]),None)
    if start:
        i=bi.index(start); three=bi[i:i+3]
        if len(three)!=3 or not all('CLOSE' in S[q] and 'GCB' in S[q] for q in three): start=None
    text=dict(wires); carry=[]; moved=set(); pending=set(); last=None
    carried_from=[]
    if start:
        for run in runs:
            if run[-1]<start: continue
            sources=list(run)
            items=[wires.get(p) or SPARE for p in run]
            if start in run:
                k=run.index(start); items=items[:k]+[('=',sister[q]) for q in three]+items[k+1:]
                sources[k:k+1]=[start]*3
            elif all(sig(x if isinstance(x,str) else x[1])==SPARE for x in items) or all(S[p]==SPARE for p in run): continue
            else:
                items=carry+items
                sources=carried_from+sources
            if start not in run and not carry: continue
            if carry: pending.update(q for q in bi if last<q<run[0])
            while len(items)>len(run):
                j=next((j for j in range(len(items)-1,-1,-1) if isinstance(items[j],str) and sig(items[j])==SPARE),None)
                if j is None: break
                items.pop(j)
                sources.pop(j)
            carry=items[len(run):]; last=run[-1]
            carried_from=sources[len(run):]
            if origins is not None: origins.update(zip(run,sources))
            for p,x in zip(run,items): text[p]=x; moved.add(p)
        displaced=[x for x in carry]
        if carry: pending.update(q for q in bi if last<q)
    val=lambda p:text.get(p)[1] if isinstance(text.get(p),tuple) else text.get(p)
    R={p:(sig(val(p),sbay) if isinstance(text.get(p),tuple) else sig(val(p),bay)) for p in pos}
    placed=set(R.values())
    # a spare in the drawing never silently deletes a function
    keep={}
    allruns=[]; 
    for p in pos:
        if R[p]!=S[p]:
            if allruns and allruns[-1][-1][:2]==p[:2] and allruns[-1][-1][2]==p[2]-1: allruns[-1].append(p)
            else: allruns.append([p])
    for run in allruns:
        sis=[S[p] for p in run]; last=max((i for i,s in enumerate(sis) if s!=SPARE and s in placed),default=-1)
        lost=[(s,p) for i,(s,p) in enumerate(zip(sis,run)) if i>last and s!=SPARE and s not in placed]
        for p in run:
            if R[p]==SPARE and lost: keep[p]=sister[lost.pop(0)[1]]
    for p in pos:
        if p in keep: out[p]=(keep[p],'DECIDE','Drawing says spare; similar device has this function')
        elif R[p]==S[p] and p in pending and S[p]!=SPARE:
            out[p]=(sister[p],'DECIDE','Same as similar device, but displaced contacts are still waiting for a channel here')
        elif R[p]==S[p]:
            out[p]=(sister[p],'SPARE' if S[p]==SPARE else 'AGREED','Similar device matches'+(' after three phase contacts' if p in moved else ''))
        else:
            out[p]=(label.get(R[p]) or val(p) or '', 'DECIDE' if p in moved else 'CHECK','Taken from wiring sheet'+(', moved for phase contacts' if p in moved else ''))
        name,tier,reason=out[p]
        name=renumber(name,bay,sbay)
        expanded=isinstance(text.get(p),tuple)
        drawing=wires[start] if expanded else val(p) or ''
        if landed is not None: landed[p]=drawing
        if expanded:
            tier,reason='CHECK','assumes three phase inputs'
        conflict,missing=differences(drawing,name)
        if (conflict or missing) and tier=='AGREED': tier='CHECK'
        out[p]=name,tier,'; '.join([reason,*conflict,*missing])
    return out,displaced
