"""Behaviour tests: timing, additive mix, dialogue, silence and old manifests."""
from array import array
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_music import RATE, FRAME, mix_music, rms, save_wave


class MusicTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.b=Path(self.temp.name)
        rt=json.loads((Path(__file__).resolve().parents[1]/'windows-runtime.json').read_text('utf8'))
        self.ff=rt['ffmpeg'];self.assets=Path(__file__).resolve().parents[1]/'assets'
        self.file=self.b/'tone.wav'
        save_wave(self.file,array('h',(round(3000*math.sin(2*math.pi*330*i/RATE)) for i in range(4*RATE))))
    def tearDown(self):self.temp.cleanup()
    def track(self,**kw):
        return dict(dict(id='bed',file='tone.wav',purpose='test scene',**{'from':0,'to':4},
                         fade_in=.01,fade_out=.01,target_rms_dbfs=-30),**kw)
    def run_mix(self,music,cues=None,voice=None,seconds=4,**extra):
        cues=[] if cues is None else cues
        voice=array('h',[0])*(seconds*RATE) if voice is None else voice
        p=dict(music=music,source_seconds=seconds,audio_stems=True,**extra)
        return mix_music(p,cues,seconds*25,voice,self.assets,self.b,self.ff,lambda n:self.b/n)
    def test_retime_scene(self):
        cues=[dict(id='1',oa=25,ob=50,a=25,b=100,samples=0)]
        _,rows,_=self.run_mix([self.track(**{'from':3,'to':4})],cues,seconds=6)
        self.assertEqual((rows[0]['start'],rows[0]['end']),(5,6))
    def test_additive_overlap(self):
        one,_,_=self.run_mix([self.track()])
        two,_,_=self.run_mix([self.track(),self.track(id='bed2')])
        self.assertAlmostEqual(rms(two)/rms(one),2,places=3)
    def test_speech_duck_and_measured_margin(self):
        voice=array('h',[0])*(4*RATE)
        voice[RATE:2*RATE]=array('h',(round(2500*math.sin(2*math.pi*180*i/RATE)) for i in range(RATE)))
        cues=[dict(id='1',oa=25,ob=50,a=25,b=50,samples=RATE)]
        _,_,qa=self.run_mix([self.track(target_rms_dbfs=-15,duck_db=-3)],cues,voice)
        self.assertGreaterEqual(qa['dialogue_margin_min_db'],9.95)
        self.assertEqual(qa['extra_ducking_cues'],1)
    def test_unvoiced_caption_does_not_duck(self):
        a,_,_=self.run_mix([self.track()])
        b,_,_=self.run_mix([self.track()],[dict(id='1',oa=25,ob=50,a=25,b=50,samples=0)])
        self.assertEqual(a,b)
    def test_authored_silence(self):
        mix,_,_=self.run_mix([self.track()],music_silence=[{'from':1,'to':2,'purpose':'hold reaction'}])
        self.assertFalse(any(mix[RATE:2*RATE]));self.assertTrue(any(mix[:RATE]))
    def test_legacy_gap_centered(self):
        cues=[dict(id='1',oa=0,ob=25,a=0,b=25,samples=0),dict(id='2',oa=75,ob=100,a=75,b=100,samples=0)]
        mix,rows,_=self.run_mix([{'after':'1','file':'tone.wav','gain':.5}],cues)
        self.assertAlmostEqual(rows[0]['start'],1.14);self.assertAlmostEqual(rows[0]['end'],2.86)
        self.assertFalse(any(mix[:RATE]));self.assertTrue(any(mix[RATE:3*RATE]))
    def test_short_file_requires_explicit_loop(self):
        with self.assertRaisesRegex(ValueError,'shorter'):self.run_mix([self.track(**{'to':6})],seconds=6)
        mix,_,_=self.run_mix([self.track(**{'to':6},loop=True)],seconds=6)
        self.assertTrue(any(mix[5*RATE:]))
        self.assertLess(max(abs(mix[i]-mix[i-1]) for i in range(3*RATE,5*RATE)),500)
    def test_peak_and_stems_bounded(self):
        voice=array('h',[25000])*(4*RATE)
        mix,_,qa=self.run_mix([self.track(target_rms_dbfs=-10,gain_db=12)],voice=voice)
        self.assertEqual(qa['clipped_samples'],0);self.assertLessEqual(qa['peak_dbfs'],-1.99)
        self.assertLess(max(map(abs,mix)),32767)
    def test_bad_manifests(self):
        cases=[self.track(**{'to':5}),self.track(gain_db=float('nan')),self.track(after='1'),
               self.track(purpose=''),self.track(gain=.5),self.track(preset='piano1')]
        for row in cases:
            with self.subTest(row=row),self.assertRaises(ValueError):self.run_mix([row])
    def test_duplicate_id_rejected(self):
        with self.assertRaisesRegex(ValueError,'duplicate'):self.run_mix([self.track(),self.track()])
    def test_fully_muted_music_verifies_as_silence(self):
        from episode import verify_sound
        mix,rows,_=self.run_mix([self.track()],music_silence=[{'from':0,'to':4,'purpose':'intentional silence'}])
        with patch('episode.subprocess.check_output',return_value=mix.tobytes()):
            self.assertIsNone(verify_sound(self.ff,'unused.mp4',mix,[],rows))
        noise=array('h',[1000])*len(mix)
        with patch('episode.subprocess.check_output',return_value=noise.tobytes()):
            with self.assertRaisesRegex(ValueError,'Unexpected sound'):
                verify_sound(self.ff,'unused.mp4',mix,[],rows)

if __name__=='__main__':unittest.main(verbosity=2)
