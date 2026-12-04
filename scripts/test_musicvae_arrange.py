"""Behavior checks for retiming and arrangement invariants; no network/inference."""
import json, tempfile, unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from musicvae_arrange import arrange,warp,rank_sequences,midi

class ArrangementTests(unittest.TestCase):
 def setUp(self):
  self.sequence={'notes':[{'pitch':64,'quantizedStartStep':0,'quantizedEndStep':4},{'pitch':66,'quantizedStartStep':8,'quantizedEndStep':12},{'pitch':62,'quantizedStartStep':20,'quantizedEndStep':28}]}
 def test_retime_inside_and_after_stretched_speech(self):
  t=[{'oa':25,'ob':50,'a':25,'b':100}]
  self.assertEqual(warp(0.5,t),.48)
  self.assertEqual(warp(1.5,t),2.56)
  self.assertEqual(warp(3,t),5)
 def test_motif_survives_and_multiple_voices_develop(self):
  notes,form=arrange({'mood':'longing'},self.sequence,20)
  self.assertGreaterEqual(sum(n['origin']=='MusicVAE' for n in notes),6)
  self.assertTrue({'piano','cello','violin'}<=set(n['instrument'] for n in notes))
  self.assertTrue(all(0<=n['start']<20 and n['start']+n['duration']<=20.0001 for n in notes))
 def test_compressed_gaps_and_tail_share_visual_mapping(self):
  t=[dict(oa=25,ob=50,a=10,b=60),dict(oa=150,ob=175,a=80,b=105,source_end=225,timeline_end=130)]
  from film_pacing import warp as visual_warp
  for frame in range(226):self.assertEqual(warp(frame/25,t),visual_warp(frame,t)/25)
  self.assertEqual(warp(4,t),2.8)
  self.assertEqual(warp(9,t),5.2)
 def test_repeated_motif_changes_as_answering_phrase(self):
  notes,_=arrange({'mood':'longing'},self.sequence,20)
  melody=[n for n in notes if n['origin']=='MusicVAE']
  self.assertNotEqual([n['pitch'] for n in melody[:3]],[n['pitch'] for n in melody[3:6]])
 def test_candidate_selection_penalizes_extreme_jumps(self):
  bad={'notes':[{'pitch':p} for p in [21,100,21,100,21,100,21]]}
  good={'notes':[{'pitch':p} for p in [60,62,64,65,64,62,60]]}
  self.assertEqual(rank_sequences({'sequences':[bad,good]})[0][1],1)
 def test_midi_contains_note_events_and_end_marker(self):
  notes,_=arrange({'mood':'fragile'},self.sequence,8)
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'cue.mid';midi(p,notes);data=p.read_bytes()
   self.assertTrue(data.startswith(b'MThd'));self.assertIn(b'MTrk',data);self.assertTrue(data.endswith(b'\xff\x2f\0'))
 def test_unknown_mood_does_not_silently_change_story(self):
  with self.assertRaises(KeyError):arrange({'mood':'unknown'},self.sequence,5)
if __name__=='__main__':unittest.main()
