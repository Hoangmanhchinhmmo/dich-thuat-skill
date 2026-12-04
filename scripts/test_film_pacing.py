"""Meaningful regression checks for opt-in gap compression and shared retiming."""
import json
import tempfile
import unittest
from array import array
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from episode import make_audio
from film_picture import warp
from film_pacing import GapPacing


class PacingTests(unittest.TestCase):
    def test_default_and_short_gaps(self):
        source=[SimpleNamespace(ident='1')]
        self.assertEqual(GapPacing({},source).keep(800,before='1'),800)
        p=GapPacing({'pacing':{'mode':'manga'}},source)
        self.assertEqual(p.keep(8,before='1'),8)
        self.assertEqual(p.keep(800,before='1'),15)

    def test_invalid_override(self):
        for row in [{'before':'2','seconds':1,'purpose':'x'}, {'before':'1','seconds':0,'purpose':'x'},
                    {'before':'1','seconds':1,'purpose':''}]:
            with self.assertRaises(ValueError):
                GapPacing({'pacing':{'mode':'manga','gaps':[row]}},[SimpleNamespace(ident='1')])

    def test_map_continuous_and_legacy(self):
        cues=[dict(oa=25,ob=50,a=10,b=60),dict(oa=150,ob=175,a=80,b=105,source_end=225,timeline_end=130)]
        mapped=[warp(i,cues) for i in range(226)]
        self.assertEqual(mapped,sorted(mapped))
        self.assertEqual([warp(i,cues) for i in [0,25,50,100,150,175,225]],[0,10,60,70,80,105,130])
        old=[dict(oa=25,ob=50,a=25,b=75),dict(oa=100,ob=125,a=125,b=175)]
        for i in range(180):
            delta=0
            for c in old:
                if i<c['oa']:break
                if i<c['ob']:
                    expected=c['a']+round((i-c['oa'])*(c['b']-c['a'])/(c['ob']-c['oa']))
                    break
                delta=c['b']-c['ob']
            else:expected=i+delta
            if not any(c['oa']<=i<c['ob'] for c in old):expected=i+delta
            self.assertEqual(warp(i,old),expected)

    def test_audio_unchanged_cue_text_silent_text_and_tail(self):
        source=[SimpleNamespace(ident='1',start=1000,end=2000),SimpleNamespace(ident='2',start=10000,end=12000)]
        project=dict(lines=[dict(id='1',ja='声',vi='Lời',role='speaker'),dict(id='2',ja='文字',vi='Chữ',role=None,min_seconds=3)],
                     voices={'speaker':{'name':'Voice','style':1}},source_seconds=15,
                     pacing={'mode':'manga','gaps':[{'before':'2','seconds':2,'purpose':'Read reaction'}]})
        data=array('h',[3000])*48000
        def fetch(_,route):return json.dumps([{'name':'Voice','styles':[{'id':1}]}] if route=='speakers' else 'test').encode()
        def mix(p,c,t,v,*args):return v,[],{}
        with tempfile.TemporaryDirectory() as tmp, patch('episode.fetch',side_effect=fetch), patch('episode.speech',return_value=data), patch('episode.mix_music',side_effect=mix):
            cues,total,voice,_,_=make_audio(project,source,Path(tmp),1,Path(tmp),Path(tmp),'unused')
            self.assertEqual([(c['id'],c['ja'],c['role']) for c in cues],[('1','声','speaker'),('2','文字',None)])
            self.assertEqual(cues[0]['samples'],len(data));self.assertEqual(cues[1]['samples'],0)
            self.assertGreaterEqual(cues[0]['b']-cues[0]['a'],51)
            self.assertEqual(cues[1]['b']-cues[1]['a'],75)
            self.assertEqual(cues[1]['a']-cues[0]['b'],50)
            self.assertEqual(total-cues[-1]['b'],50)
            self.assertEqual(warp(375,cues),total)
            self.assertEqual(len(voice),total*960)
            self.assertTrue(all(voice[cues[0]['a']*960: cues[0]['a']*960+len(data)]))
            self.assertFalse(any(voice[cues[1]['a']*960:]))

if __name__=='__main__':unittest.main()
