import unittest
from pipeline import Row, valid, replace

class Validation(unittest.TestCase):
    def test_sources(self):
        row=Row('1','/a','Name','','','3 characters')
        self.assertFalse(valid(row,'ok',' '))
        self.assertFalse(valid(row,'ok','p1',True))
        self.assertFalse(valid(row,'long','p1'))
        self.assertTrue(valid(row,'ok','p1'))
    def test_range(self):
        self.assertFalse(valid(Row('1','/a','delay','','s','0 - 2'),'3','p1'))
    def test_bytes(self):
        self.assertEqual(replace('1,"/a,b",Name,"old",,x\r\n','new'),'1,"/a,b",Name,"new",,x\r\n')

from draft import references, bi_id, meaning, inspect_logic
from pipeline import generate, table
from tempfile import TemporaryDirectory
from pathlib import Path
import csv


class Draft(unittest.TestCase):
    def test_follow(self):
        a,b=(2,'BI',1),(2,'BI',18)
        self.assertEqual(references({a:'Q1 OPEN',b:'Q2 OPEN'},{b:'Q1 OPEN',a:'Q2 OPEN'})[bi_id(a)],'200B028101111110')

    def test_normal(self):
        for a,b in [('Q02 HES OPEN','Q2 ES OPN'),('CB SPR CHRGED','GCB SPRING CHARGED'),('MCB TR','MCB TRIP')]:
            self.assertEqual(meaning(a),meaning(b))

    def test_downstream_swap_once(self):
        from sheets import Tables
        a,b=(1,'BI',1),(1,'BI',2)
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            out=root/'review5'
            out.mkdir()
            cfg=dict(device='TEST_101',bay='B',number='101',template='base')
            for kind in ('io','setting'):
                (root/f'base_{kind}.csv').write_text(
                    'Type:,GXX100-01\nDevice:,TEST_101\nBay:,B\n'
                    '1,/IO/Slot1 (BI1)/X,BI1_Name,ALPHA,,14 characters\n'
                    '2,/IO/Slot1 (BI1)/Y,BI2_Name,BETA,,14 characters\n'
                    f'3,/Logic,Input signal1,{bi_id(a)},,\n')
            proof=Tables()
            proof.wires={a:(1,'BETA','','',''),b:(1,'ALPHA','','','')}
            proof.uncertain=proof.conflicts=set()
            generate(root,out,cfg,proof,[],[],target='GXX100-01')
            for kind in ('io','setting'):
                draft=next(out.rglob('*_'+kind+'.csv'))
                self.assertEqual(table(draft)[1][5].value,bi_id(b))

    def test_keep_wiring_and_model_gate(self):
        from sheets import Tables
        from pipeline import group_errors
        a,b=(1,'BI',1),(2,'BO',1)
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            cfg=dict(device='TEST_101',bay='B',number='101',template='base')
            header='Type:,GXX100-01\nDevice:,TEST_101\nBay:,B\n'
            (root/'base_io.csv').write_text(header+
                '1,/Slot1 (BI1)/X,BI1_Name,ALPHA,,14 characters\n'
                '2,/Slot2 (BO1)/Z,BO1_Name,BETA,,14 characters\n'
                '3,/Slot2 (BO1)/Z,Input signal1,123456789ABCDEF0,,\n')
            (root/'base_setting.csv').write_text(header+f'4,/Logic,Binary Signal1,{bi_id(a)},,\n')
            proof=Tables()
            proof.wires={a:(1,'GAMMA','','',''),b:(2,'TO 86-22 TRIP RELAY','','','')}
            for model in ('GXX100-01','GXX100-02',''):
                out=root/(model or 'unknown')
                out.mkdir()
                generate(root,out,cfg,proof,[],[],target=model,unread=[7,9])
                summary=(out/'SUMMARY.md').read_text(encoding='utf8')
                self.assertIn('2 drawing pages not read: 7, 9',summary)
                if model!='GXX100-01':
                    self.assertFalse(list(out.rglob('*_setting.csv')))
                    self.assertFalse((out/'wiring.csv').exists())
                    self.assertTrue((out/'DRAFT_NOT_APPROVED/names.csv').exists())
                    if not model:self.assertIn('target model unknown, confirm',summary)
                    continue
                self.assertIn('TO 86-22 TRIP RELAY',summary.split('## Review')[0])
                self.assertIn('still points to Slot 1 BI1, which now carries GAMMA',(out/'wiring.csv').read_text())
                self.assertIn('SETTING NOT CHANGED Binary Signal1 still uses Slot 1 BI1, now GAMMA (was ALPHA)',summary)
                self.assertIn('2 unresolved values kept',summary)
                for kind in ('io','setting'):
                    data=next(out.rglob('*_'+kind+'.csv')).read_text()
                    self.assertIn(bi_id(a) if kind=='setting' else '123456789ABCDEF0',data)
                with (out/'review.csv').open(encoding='utf-8-sig') as f:
                    self.assertEqual([r['confidence'] for r in csv.DictReader(f)],['DECIDE','DECIDE'])

    def test_spelling(self):
        from pipeline import group_errors
        a=[1,'sheet','card','BI1','L0W',3,'LOW','','Check spelling. Change L0W to LOW.']
        b=a.copy()
        b[3]='BI2'
        mismatch=a[:-1]+['Check contact']
        result=group_errors([[],a,b,mismatch])
        self.assertEqual(result[1],mismatch)
        self.assertEqual(result[2][3],'BI1 | BI2')
        self.assertEqual(len(result),3)

    def test_outputs(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            cfg=dict(device='TEST_101',bay='B',number='101',template='base')
            for kind in ('io','setting'):
                (root/f'base_{kind}.csv').write_bytes(b'Type:,GXX100-01\nDevice:,TEST_101\r\nBay:,B\r\n1,/IO/BI/Slot1 (BI3)/OLD,BI1_Name,"OLD",,"14 characters"\r\n')
            from sheets import Tables
            proof=Tables()
            proof.wires={(1,'BI',1):(5,'NEW','','','')}
            out=root/'draft'
            out.mkdir()
            (root/'decisions.csv').write_text('approval\\nAPPROVED\\n')
            generate(root,out,cfg,proof,[],[],target='GXX100-01')
            self.assertFalse((out/'APPROVED_ROWS_ONLY').exists())
            self.assertFalse((out/'form.csv').exists())
            self.assertEqual(table(next(out.rglob('*_io.csv')))[1][3].value,'NEW')
            self.assertEqual(table(next(out.rglob('*_setting.csv')))[1][3].value,'NEW')

    def test_output_chain_and_swap(self):
        from draft import wiring
        a,b,c=[(5,'BO',i) for i in (1,2,17)]
        self.assertEqual(bi_id(c),'200B058002101113')
        old={a:'ALPHA',b:'BETA',c:'GAMMA'}
        for v in ('GAMMA','DELTA'):
            moves=references(old,{a:v,b:'ALPHA',c:'BETA'})
            self.assertEqual(moves[bi_id(a)],bi_id(b))
            self.assertEqual(moves[bi_id(b)],bi_id(c))
        new={a:'BETA',b:'ALPHA',c:'GAMMA'}
        self.assertEqual(references(old,new),{bi_id(a):bi_id(b),bi_id(b):bi_id(a)})
        rows={}
        for i,val in enumerate(['Normal','Inverse','Normal']):
            rows[2*i]=Row(str(i),'/x','Name','','','')
            rows[2*i+1]=Row(str(i),'/x','INVERSE-SW',val,'','')
        result=wiring(rows,{a:0,b:2,c:4},old,new)
        self.assertEqual(result[rows[1][:3]][0],'Inverse')
        self.assertEqual(result[rows[3][:3]][0],'Normal')

    def test_polarity_and_missing(self):
        from fuse import fuse
        p=(1,'BI',1)
        for a,b in [('OPEN','CLOSE'),('HEALTHY','UNHEALTHY'),('NORMAL','ABNORMAL'),
                    ('SELECT','DESELECT'),('ON','OFF'),('IN','OUT'),('LOCAL','REMOTE'),
                    ('HIGH','LOW'),('FAIL','OK'),('ENABLE','DISABLE'),('TRIP','RESET'),
                    ('SPRING DISCHARGED','SPRING CHR'),('DS OPEN','OPEN')]:
            label,tier,reason=fuse({p:a},{p:b},'7','1')[0][p]
            self.assertNotEqual(tier,'AGREED',a)
            if a.startswith('SPRING'):
                self.assertEqual(label,b)
                self.assertIn('Drawing says DISCHARGED, relay label says CHARGED. Confirm contact sense.',reason)

    def test_distinct_names(self):
        from draft import short_name
        names=[short_name('220V DC SOURCE-'+n+' CONTROL SUPPLY FAIL',14) for n in ('I','II')]
        self.assertTrue(all(names))
        self.assertNotEqual(*names)
        self.assertIn('TR',short_name('ZONE TRIP(1-9R/Y/B)',14))
        self.assertIn('AL',short_name('LOW GAS PRESSURE LVL-1 ALARM(1-9R/Y/B)',14))
        self.assertIn('-VE',short_name('FOR REMOTE CLOSING (-VE BREAKING)',14))

    def test_cpl(self):
        from draft import wiring
        a,b=(1,'BI',1),(1,'BI',2)
        rows={i:Row(str(i),'/x',n,v,'','') for i,(n,v) in enumerate([
            ('BI1_Name','ONE'),('BI1_CPL','On'),('BI2_Name','TWO'),('BI2_CPL','Off')])}
        result=wiring(rows,{a:0,b:2},{a:'ONE',b:'TWO'},{a:'TWO',b:'ONE'})
        self.assertEqual(result[rows[1][:3]][0],'Off')
        self.assertEqual(result[rows[3][:3]][0],'On')

    def test_report_and_placeholder(self):
        from unittest.mock import patch
        from sheets import Tables
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            cfg=dict(device='TEST_101',bay='B',number='101',template='base')
            header='Type:,GXX100-01\nDevice:,TEST_101\nBay:,B\n'
            for kind in ('io','setting'):
                (root/f'base_{kind}.csv').write_text(header+'1,/Slot2 (BO1)/X,BO1_Name,#7_BO1,,14 characters\n')
            proof=Tables()
            p=(2,'BO',1)
            proof.wires={p:(1,'SPARE','','','')}
            out=root/'names'
            out.mkdir()
            generate(root,out,cfg,proof,[],[])
            self.assertIn('#2_BO1',(out/'DRAFT_NOT_APPROVED/names.csv').read_text())
            proof.wires={p:(1,'NEW','','','')}
            out=root/'draft'
            out.mkdir()
            with patch('pipeline.inspect_logic',return_value=[]) as check:
                generate(root,out,cfg,proof,[],[],target='GXX100-01')
                self.assertEqual(check.call_args.args[1][p],'NEW')
                self.assertEqual(check.call_args.args[0][3].value,'NEW')

    def test_critical(self):
        from fuse import differences,fuse
        p=(1,'BI',1)
        for left,right in [('DS','ES'),('HES','DS'),('TRAFO1','TRAFO2'),('86-11','96-11'),
                           ('86-22 & 86-11','86-22'),('33KV','400KV'),('R','B'),('1-2','1-3'),
                           ('Q01','Q02'),('OPEN','CLOSE'),('TRIP','ALARM'),('NORMAL','REMOTE'),('LOCAL','REMOTE')]:
            self.assertTrue(differences(left,right)[0],left)
            self.assertNotEqual(fuse({p:left},{p:right},'7','1')[0][p][1],'AGREED')
        self.assertIn('missing',fuse({p:'DS OPEN'},{p:'OPEN'},'7','1')[0][p][2])
        for suffix in ('RYB','R/Y/B',' (R/Y/B)'):
            v='L1 AL 1-9'+suffix
            self.assertEqual(fuse({p:'SPARE'},{p:v},'7','1')[0][p][0],'L1 AL 7-9'+suffix)

    def test_empty_caption_and_zone_reference(self):
        from pipeline import combine
        from fuse import renumber
        a=(1,'BI',1)
        self.assertEqual(combine({a:'TRIP'},{a:''},'7','1')[0][a][1],'DECIDE')
        self.assertFalse(references({a:renumber('L1 AL 1-9RYB','7','1')},{a:'L1 AL 7-9RYB'}))

    def test_close_command_trip(self):
        from sheets import Tables
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            out=root/'out'
            out.mkdir()
            cfg=dict(device='TEST_101',bay='B',number='101',template='base')
            header='Type:,GXX100-01\nDevice:,TEST_101\nBay:,B\n'
            (root/'base_io.csv').write_text(header+'1,/Slot5 (BO1)/X,BO1_Name,TRIP,,14 characters\n')
            (root/'base_setting.csv').write_text(header+'2,/Logic,DPOS01-OEXBORD,200B058002001113,,\n')
            proof=Tables()
            proof.wires={(5,'BO',1):(1,'TRIP','','','')}
            generate(root,out,cfg,proof,[],[],target='GXX100-01')
            self.assertIn('DECIDE Close command',(out/'SUMMARY.md').read_text().split('## Review')[0])

    def test_bleed(self):
        import pymupdf
        from sheets import circuit
        doc=pymupdf.open()
        page=doc.new_page(width=600,height=800)
        for x,y,s in [(25,740,'DEV BI CIRCUIT-1'),(25,650,'BI1A'),(25,680,'T1'),(100,590,'BI01'),(154,590,'BI02')]:
            page.insert_text((x,y),s)
        for x,s in [(96,'FIRST'),(127,'LOW GAS'),(138,'PRESSURE'),(149,'ALARM')]:
            page.insert_text((x,120),s,rotate=90)
        rows=circuit(page,'DEV','GRT200')[2]
        self.assertEqual(rows['BI',1][0],'FIRST')
        self.assertEqual(rows['BI',2][0],'LOW GAS PRESSURE ALARM')


class DrawingTests(unittest.TestCase):
    def test_titles_and_devices(self):
        import pymupdf
        from sheets import classify
        doc=pymupdf.open()
        for name in ('M1TP','M2TP','87B1'):
            page=doc.new_page()
            page.insert_text((40,40),name+' BI,BO& LED CONFIGURATION')
            page.insert_text((40,70),name+' (GRT200)')
            page.insert_text((40,95),'BI1A-T6')
        self.assertEqual(classify(doc[1],'M2TP','GRT200'),{6:'BI1'})
        self.assertFalse(classify(doc[0],'M2TP','GRT200'))
        self.assertFalse(classify(doc[1],'M2TP','GBU200'))
        self.assertEqual(classify(doc[2],'87B1','GRT200'),{6:'BI1'})

    def test_wiring_priority(self):
        import pymupdf
        from sheets import circuit, bind_wires, bind, classify, table_text
        from pipeline import combine, error_row
        doc=pymupdf.open()
        page=doc.new_page(width=600,height=800)
        for x,y,s in [(25,740,'DEV BI CIRCUIT-1'),(25,650,'BI1A'),(25,680,'T1'),
                      (25,700,'GRT200'),(100,590,'BI01'),(200,590,'BI02')]:
            page.insert_text((x,y),s)
        for x,s in [(96,'MAIN'),(109,'ALARM'),(204,'SPARE')]:
            page.insert_text((x,125),s,rotate=90)
        page.set_rotation(90)
        sheet=doc.new_page(width=600,height=800)
        for x,y,s in [(20,40,'DEV BI,BO& LED CONFIGURATION'),(20,75,'BI1A-T1'),
                      (20,110,'BI1'),(70,110,'OLD'),(20,145,'BI2'),(70,145,'TRIP')]:
            sheet.insert_text((x,y),s)
        doc=pymupdf.open(stream=doc.tobytes(),filetype='pdf')
        blocks=classify(doc[1],'DEV','GRT200')
        data=[(2,*r) for r in table_text(doc[1],blocks)]
        a,b=(1,'BI',1),(1,'BI',2)
        base={a:'OLD',b:'TRIP'}
        cards={1:'BI1'}
        proof=bind({2:blocks},cards,data,base,[])
        wires={1:circuit(doc[0],'DEV','GRT200')}
        readings,_=bind_wires(wires,cards,base,[],[])
        result,_=combine(base,{p:v[1] for p,v in readings.items()},'1','2')
        self.assertEqual(result[a][:2],('MAIN ALARM','CHECK'))
        self.assertEqual(result[b][:2],('OLD','DECIDE'))
        row=error_row(1,'DEV BI CIRCUIT-1','BI1',a,readings[a][1],*proof[a],'','Check contact')
        self.assertEqual(row,[1,'DEV BI CIRCUIT-1','Slot 1 (BI1)','BI1','MAIN ALARM',2,'OLD','','Check contact'])

    def test_cards(self):
        from pipeline import card_map
        src={6:'BI1',7:'BO1',8:'BIO1'}
        dst={1:'BI1',2:'BO1',3:'BIO1'}
        self.assertEqual(card_map(src,dst),{6:1,7:2,8:3})
        with self.assertRaisesRegex(ValueError,'BLOCK'):
            card_map(src,{**dst,4:'BI1'})

    def test_carry(self):
        from pipeline import combine,possible_shared
        from collections import Counter
        ps=[(slot,'BI',n) for slot in (1,2) for n in range(1,4)]
        src=dict(zip(ps,['GCB R CLOSE','GCB Y CLOSE','GCB B CLOSE','ONE','TWO','SPARE']))
        wires=dict(zip(ps,['GCB (R/Y/B) CLOSE','ONE','TWO','SPARE','SPARE','SPARE']))
        self.assertTrue(possible_shared(ps[0],wires[ps[0]],src))
        wires[ps[3]]='THREE'
        landed,origins={},{}
        result,lost=combine(src,wires,'1','2',landed,origins)
        self.assertEqual(origins[ps[3]],ps[1])
        self.assertEqual(landed[ps[3]],'ONE')
        self.assertTrue(all(result[p][1]=='CHECK' and 'assumes three phase inputs' in result[p][2] for p in ps[:3]))
        self.assertEqual([result[p][0] for p in ps],list(src.values()))
        self.assertEqual(lost,['THREE'])
        counts=Counter(v[1] for v in result.values())
        self.assertEqual((counts['AGREED'],counts['SPARE']),(2,1))

    def test_moved_settings_in_summary(self):
        from pipeline import moved_settings
        p=(3,'BI',22)
        log=[['1','x','SEL-NO','NEW','Follow moved contact','S','old',''],['2','x','OTHER','NEW','kept','S','old','YES']]
        self.assertEqual(moved_settings(log,{'NEW':p},{p:'SW REMOTE'},{p:['','','DECIDE','']}),
                         ['- SETTING CHANGED SEL-NO now uses Slot 3 BI22 - SW REMOTE (DECIDE). Confirm this contact.'])

    def test_logic(self):
        from score import correct_wires
        for mode in ('OR','AND','XOR'):
            self.assertEqual(correct_wires((mode,['B','A']),(mode,['A','B'])),0 if mode=='XOR' else 2)


if __name__=='__main__':
    unittest.main(verbosity=2)

