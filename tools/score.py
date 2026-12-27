"""Audit seen drafts. Report inherited wiring separately from new assignments."""
import csv
import sys
from pathlib import Path
from collections import Counter, defaultdict
from pipeline import table, write
from draft import meaning, channel_rows, SPARE


def load(file):
    rows=table(file)[1]
    names={p:rows[i].value for p,i in channel_rows(rows).items()}
    links={r.id:r for r in rows.values() if r.name.startswith('Input signal')}
    return names,links


def wire_groups(rows):
    positions={i:p for p,i in channel_rows(rows).items()}
    groups=defaultdict(list)
    logic={}
    p=None
    for i,r in rows.items():
        if i in positions:
            p=positions[i]
        elif p and r.name=='LOGIC-SW':
            logic[p]=r.value
        elif p and r.name.startswith('Input signal'):
            groups[p].append(r.value)
    return {p:(logic.get(p),values) for p,values in groups.items()}


def correct_wires(actual,expected):
    mode,values=expected
    other,got=actual
    if mode!=other:
        return 0
    if mode in ('AND','OR'):
        return len((set(values)&set(got))-{''})
    return sum(bool(x) and x==y for x,y in zip(values,got))


def score(out,truth):
    folder=out/'DRAFT_NOT_APPROVED'
    names,wires=load(next(folder.glob('*_io.csv')))
    expected,links=load(truth)
    with (out/'review.csv').open(encoding='utf-8-sig',newline='') as f:
        review={(int(r['slot']),r['kind'],int(r['channel'])):r for r in csv.DictReader(f)}
        flags={p:(r['decision'] or ('CHECK' if r['confidence']=='CHECK' else '')) for p,r in review.items()}
    with (folder/'changes.csv').open(encoding='utf-8-sig',newline='') as f:
        changes={r['id'] for r in csv.DictReader(f) if r['file']=='io'}
    with (out/'wiring.csv').open(encoding='utf-8-sig',newline='') as f:
        checked={r['id'] for r in csv.DictReader(f)}
    audit=[['position','expected','draft','classification','decision']]
    counts=Counter()
    questions=out/'questions.csv'
    if questions.exists():
        with questions.open(encoding='utf-8-sig',newline='') as f:
            counts['questions']=len(list(csv.DictReader(f)))
    for field in ('fixed','broken','wrong-in-AGREED'):
        counts[field]=0
    available=defaultdict(list)
    for p,v in names.items():
        if meaning(v)!=meaning(expected.get(p,'')):
            available[p[1],meaning(v)].append(p)
    previous=out.parent/'review4'/'review.csv'
    prior={}
    if previous.exists():
        with previous.open(encoding='utf-8-sig') as f:
            prior={(int(r['slot']),r['kind'],int(r['channel'])):r['draft'] for r in csv.DictReader(f)}
    regressions=[['position','comparison','metric','finished','draft','page','caption','reason']]
    literal=Counter()
    for p,v in expected.items():
        row=review.get(p,{})
        for source,old in [('sister',row.get('before')),('review4',prior.get(p))]:
            if old is None:
                continue
            for metric,match in [('literal',str),('meaning',meaning)]:
                if (metric=='literal' and p[1]=='LED') or (metric=='meaning' and meaning(v)==SPARE):
                    continue
                if match(old)==match(v)!=match(names.get(p,'')):
                    caption=row.get('drawing','')
                    reason=('Wording differs' if meaning(v)==meaning(names.get(p,'')) else
                            'Table differs from file' if p[1]=='LED' else
                            'Drawing differs from file' if meaning(caption)!=meaning(v) else 'Check abbreviation or placement')
                    regressions.append([str(p),source,metric,v,names.get(p),row.get('page'),caption,reason])
        if p[1]!='LED':
            tag='IO'
            correct=names.get(p)==v
            inherited=row.get('before')==v
            for field,label in [('before','sister'),('draft','draft')]:
                literal['compact '+label]+=''.join(row.get(field,'').split()).upper()==''.join(v.split()).upper()
            literal[tag]+=1
            literal['AGREED']+=row.get('confidence')=='AGREED'
            literal[tag+' sister']+=inherited
            literal[tag+' baseline']+=row.get('baseline',row.get('before'))==v
            literal[tag+' draft']+=correct
            literal[tag+' fixed']+=correct and not inherited
            literal[tag+' broken']+=inherited and not correct
            literal[tag+' wrong-in-AGREED']+=not correct and row.get('confidence')=='AGREED'

        actual=names.get(p,'')
        flag=flags.get(p,'')
        row=review.get(p,{})
        if meaning(v)!=SPARE:
            counts['total']+=1
            correct=meaning(actual)==meaning(v)
            inherited=meaning(row.get('before',''))==meaning(v)
            counts['sister']+=inherited
            counts['baseline']+=meaning(row.get('baseline',row.get('before','')))==meaning(v)
            counts['fixed']+=correct and not inherited
            counts['broken']+=inherited and not correct
        if row.get('confidence')=='AGREED' and meaning(actual)!=meaning(v):
            counts['wrong-in-AGREED']+=1
        if meaning(v)==SPARE:
            if meaning(actual)==SPARE:
                continue
            result='extra'
        elif meaning(v)==meaning(actual):
            result='exact'
        elif available[p[1],meaning(v)]:
            result='moved'
            available[p[1],meaning(v)].pop()
        elif meaning(actual)==SPARE:
            result='missing'
        else:
            result='wrong'
        counts[result]+=1
        if result!='extra' and flag:
            counts['review channels']+=1
        if result!='exact' and not flag:
            counts['unflagged names']+=1
        audit.append([str(p),v,actual,result,flag])
    for code,r in links.items():
        actual=wires[code].value if code in wires else ''
        if not actual and not r.value:
            continue
        if not r.value:
            result='extra wire'
        elif actual==r.value:
            result='new correct' if code in changes else 'inherited correct'
        else:
            result='wrong wire' if actual else 'missing wire'
        if actual!=r.value and code not in checked:
            counts['unflagged wires']+=1
        counts[result]+=1
        audit.append([code+' '+r.path,r.value,actual,result,'check' if code in checked else ''])
    write(out/'seen-audit.csv',audit)
    write(out/'regressions.csv',regressions)
    actual=wire_groups(table(next(folder.glob('*_io.csv')))[1])
    wanted=wire_groups(table(truth)[1])
    print('set wires',sum(correct_wires(actual.get(p,(None,[])),g) for p,g in wanted.items()),'agreed',sum(r['confidence']=='AGREED' for r in review.values()))
    print('literal',dict(literal))
    print('seen',truth.name,dict(counts),'nonempty wires',sum(bool(r.value) for r in links.values()))


if __name__=='__main__':
    score(*map(Path,sys.argv[1:]))
