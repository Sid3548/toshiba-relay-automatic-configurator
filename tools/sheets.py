"""Bind numbered drawing tables to export cards."""
import re
from collections import defaultdict
from draft import meaning, SPARE, align, function

CARD = re.compile(r'(BIO?\d*|BO\d*)A?-T(\d+)')
MODEL = r'G[A-Z]{2}\d{3}'
DEVICE = r'[A-Z0-9]+'

class Tables(dict):
    pass


def classify(page, device, model):
    text = page.get_text().upper()
    titles = set(re.findall(r'\b('+DEVICE+r')\s+(?=(?:BI|BO|LED)[ ,/&BIOLED]*\s*CONFIGURATION)', text))
    heads = re.findall(r'\b('+DEVICE+r')\s*\(('+MODEL+r')\)|('+MODEL+r')\s*\(('+DEVICE+r')\)', text)
    owners = {a or d for a,b,c,d in heads if (b or c)==model}
    if device not in (titles or owners) or (heads and device not in owners):
        return {}
    words = [(x,y,s.upper()) for x,y,_,_,s,*_ in page.get_text('words')]
    names = titles | {a or d for a,b,c,d in heads}
    anchors = [(x,y,s.split('(')[0].strip('()')) for x,y,s in words
               if s.split('(')[0].strip('()') in names]
    def owned(x,y):
        if len(names)==1:
            return True
        above=[((x-u)**2+(y-v)**2,name) for u,v,name in anchors if v<y]
        return bool(above) and min(above)[1]==device
    blocks = {int(m[2]):m[1] for x,y,s in words if (m:=CARD.fullmatch(s)) and owned(x,y)}
    if any(re.fullmatch('LED0?1',s) and owned(x,y) for x,y,s in words):
        blocks[0]='LED'
    return blocks


def bind(sheets, cards, data, base, issues):
    result=Tables()
    result.uncertain=set()
    result.mapping={}
    groups=defaultdict(list)
    for page,t,k,n,label,conf,problem in data:
        card=sheets.get(page,{}).get(t)
        if not card or not (card.startswith(k) or card.startswith('BIO') and k=='BO'):
            continue
        groups[page,t,card].append((k,n,label,conf,problem))
    for (page,t,card),rows in groups.items():
        slots=sorted(i for i,v in cards.items() if v==card)
        terminals=sorted({j for sheet in sheets.values() for j,v in sheet.items() if v==card})
        def anchors(i):
            a=[meaning(base[i,k,n]) for k,n,*_ in sorted(rows) if (i,k,n) in base]
            b=[meaning(s) for k,n,s,c,e in sorted(rows) if c=='high' and not e and meaning(s)!=SPARE]
            return len(align(a,b))
        scores={i:anchors(i) for i in slots}
        slot=slots[terminals.index(t)] if len(slots)==len(terminals) else None
        if slot is None or scores[slot]<max(scores.values()):
            issues.append(f'DECIDE page {page}, {card}-T{t}. Check card order and matching labels {scores}.')
            result.uncertain.update(p for p in base if p[0] in ([slot] if slot is not None else slots))
            continue
        for k,n,s,c,e in rows:
            p=slot,k,n
            if p not in base:
                continue
            if e or c!='high' or p in result or p in result.uncertain:
                issues.append(f'Page {page} {p} check {s} {e}')
                result.uncertain.add(p)
                result.pop(p,None)
            else:
                result.mapping[page,t,k,n]=p
                result[p]=page,s.strip('()') if s=='(SPARE)' else s
    return result

def circuit(page,device,model):
    """Coordinates are in unrotated PDF space, including on /Rotate pages."""
    from statistics import median
    text=page.get_text().upper()
    if not re.search(r'(?m)^\s*'+re.escape(device)+r'\s+B(?:IO|I|O)\s+CIRCUIT\b',text):
        return
    terminals=set(re.findall(r'^T(\d+)$',text,re.M))
    cards=set(re.findall(r'^(BIO?\d+|BO\d+)A$',text,re.M))
    if len(terminals)!=1 or len(cards)!=1:
        return
    spans=[]
    pins=[]
    h=page.cropbox.height
    for block in page.get_text('dict',flags=0)['blocks']:
        for line in block.get('lines',[]):
            for span in line['spans']:
                x,y,u,v=span['bbox']
                s=span['text'].strip()
                if not s:
                    continue
                x=(x+u)/2
                spans.append((x,y,v,s,abs(line['dir'][1])>.9))
                if m:=re.fullmatch(r'(BI|BO)0*(\d+)(?:\([A-Z]+\))?',s):
                    pins.append((x,y,m[1],int(m[2])))
    if not pins:
        return
    split=any(abs(x-u)<h*.02 and abs(y-v)>h*.05 for x,y,*_ in pins for u,v,*_ in pins)
    mid=(min(p[1] for p in pins)+max(p[1] for p in pins))/2
    contacts=[]
    for path in page.get_drawings():
        for item in path['items']:
            if item[0]!='l':
                continue
            a,b=sorted(item[1:],key=lambda p:p.y)
            dy=b.y-a.y
            if .012*h<dy<.019*h and .27<abs(a.x-b.x)/dy<.62:
                contacts.append((b.x,b.y,'NC' if a.x>b.x else 'NO'))
    rows={}
    for bottom in ([False,True] if split else [False]):
        bank=sorted(p for p in pins if (split and p[1]>mid)==bottom)
        gaps=[b[0]-a[0] for a,b in zip(bank,bank[1:])]
        pitch=median(gaps) if gaps else h*.065
        if pitch<=0:
            continue
        def column(x):
            # Printed channel numbers sit to the right of the contact centre.
            return min(bank,key=lambda p:abs(p[0]-.23*pitch-x))
        labels=defaultdict(list)
        refs=defaultdict(list)
        for x,y,v,s,vertical in spans:
            pin=column(x)
            if abs(x-pin[0]+.23*pitch)>.59*pitch or (bottom and y<pin[1]) or (not bottom and v>pin[1]):
                continue
            if re.fullmatch(r'/?(?:\+\w+/)?\d+\.\d+:[A-Z]|-\S+|Q\d+',s):
                if s.startswith('-'):
                    pin=column(x+.31*pitch)
                refs[pin].append(s)
            elif vertical and s not in ('XC','XIF','XIC') and (y>.80*h if bottom else v<.20*h) and re.search('[A-Za-z]',s) and not s.islower() and not re.search('[a-z]{3}',s):
                labels[pin].append((x,s))
            elif s=='SPARE':
                labels[pin].append((x,s))
        # Adjacent vertical lines of one caption share a narrow line pitch.
        groups=[]
        for x,s in sorted(item for items in labels.values() for item in items):
            if not groups or x-groups[-1][-1][0]>.28*pitch:
                groups.append([])
            groups[-1].append((x,s))
        labels.clear()
        for group in groups:
            labels[column(median(x for x,_ in group))].extend(group)
        for pin in bank:
            x,y,k,n=pin
            modes={mode for u,v,mode in contacts if column(u)==pin and abs(u-x)<pitch*.7
                   and .2*h<v<.8*h and (v>y)==bottom and k=='BI'}
            rows[k,n]=(' '.join(dict.fromkeys(s for _,s in sorted(labels[pin]))), ' '.join(refs[pin]),
                       next(iter(modes)) if len(modes)==1 else '')
    return int(terminals.pop()),cards.pop(),rows,sorted(set(re.findall(r'\b'+MODEL+r'\b',text))-{model})


def bind_wires(circuits,cards,base,data,issues):
    readings={}
    conflicts=set()
    for page,(t,card,rows,models) in circuits.items():
        slots=sorted(i for i,v in cards.items() if v==card)
        ts=sorted({a for a,b,*_ in circuits.values() if b==card})
        slot=slots[ts.index(t)] if len(ts)==len(slots) else t if t in slots else None
        if models:
            issues.append(f'Check model on wiring page {page}. Printed {models}.')
        if slot is None:
            issues.append(f'DECIDE page {page}. Cannot match {card} T{t} to {slots}.')
            continue
        for (k,n),(label,refs,mode) in rows.items():
            p=slot,k,n
            if p not in base:
                issues.append(f'Page {page} T{t} {k}{n} has no export channel.')
                continue
            images=[(s,c,e) for q,a,b,i,s,c,e in data if (q,a,b,i)==(page,t,k,n)]
            if p in readings or any(
                    function(s)!=function(label) or c!='high' or e for s,c,e in images):
                conflicts.add(p)
            readings[p]=(page,label,refs,mode,' | '.join(s for s,c,e in images))
    return readings,conflicts

def printed(page,blocks):
    """Capture explicit mode and timer cells on the numbered row."""
    words=[(x,(y+h)/2,s.upper()) for x,y,_,h,s,*_ in page.get_text('words')]
    heads=[(x,y,int(m[2])) for x,y,s in words if (m:=CARD.fullmatch(s)) and int(m[2]) in blocks]
    for x,y,s in words:
        m=re.fullmatch(r'(BI|BO|LED):?(\d+)',s)
        if not m:
            continue
        k,n=m[1],int(m[2])
        ts=[t for u,v,t in heads if abs(u-x)<25 and v<y]
        if k=='LED' and 0 in blocks:
            t=0
        elif len(ts)==1:
            t=ts[0]
        else:
            continue
        right=min((u for u,v,a in heads if u>x+30),default=x+260)
        cells=sorted((u,a) for u,v,a in words if x<u<right and abs(y-v)<4)
        for u,a in cells:
            if a in ('NORMAL','INVERSE'):
                reset=any(abs(w-u)<20 and v<y and b=='RESET' for w,v,b in words)
                yield t,k,n,'Reset mode' if reset else 'INVERSE-SW',a
            elif a in ('LATCH','DELAY','DWELL','BLINK'):
                yield t,k,n,'TIMER-SW',a
            elif re.fullmatch(r'\d+(?:\.\d+)?S?',a):
                headers=[b for w,v,b in words if abs(w-u)<18 and 0<y-v<500 and b in ('ON','OFF','TIMER')]
                if 'TIMER' in headers and ('ON' in headers)!=('OFF' in headers):
                    yield t,k,n,('On' if 'ON' in headers else 'Off')+' Delay Timer',a.rstrip('S')

def table_text(page,blocks):
    """Read only the first caption span beside each numbered row."""
    spans=[(s['bbox'][0],s['origin'][1],s['text'].strip())
           for b in page.get_text('dict',flags=0)['blocks'] for line in b['lines']
           if line['dir'][0]>.95 for s in line['spans'] if s['text'].strip()]
    heads=[(x,y,int(m[2])) for x,y,s in spans if (m:=CARD.fullmatch(s)) and int(m[2]) in blocks]
    scale=page.cropbox.width/1191
    for x,y,s in spans:
        m=re.fullmatch(r'(BI|BO|LED):?0*(\d+)',s)
        if not m:
            continue
        kind,n=m[1],int(m[2])
        above=[(y-v,t) for u,v,t in heads if abs(u-x)<30*scale and v<y]
        if kind=='LED' and 0 in blocks:
            t=0
        elif above:
            t=min(above)[1]
        else:
            continue
        right=min((u for u,v,a in heads if u>x+30*scale),default=x+240*scale)
        cells=sorted((u,a) for u,v,a in spans if x<u<right and abs(y-v)<3*scale)
        if cells and cells[0][1].upper() not in ('NORMAL','INVERSE','LATCH','DELAY','FIX'):
            yield t,kind,n,cells[0][1],'high',''
