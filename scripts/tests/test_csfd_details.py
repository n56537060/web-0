import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from export_catalog import csfd_details

class DetailTests(unittest.TestCase):
 def test_synopsis_attribution_runtime_and_people(self):
  html="""<div class="origin">USA <span>2020</span> 12x43 min</div>
  <div class="plot-full"><p>A &amp; B.<em>(Distributor)</em></p></div>
  <div><h4>Re\u017eie:</h4><a href="/tvurce/1-name/">Director</a></div>
  <div><h4>Hraj\u00ed:</h4><a href="/tvurce/2-name/">Actor</a><span><a href="/tvurce/3-other/">Other</a></span><a href="javascript:void(0)">more</a></div>"""
  d=csfd_details(html)
  self.assertEqual(d['runtime'],'12x43 min')
  self.assertEqual(d['description'],'A & B. (Distributor)')
  self.assertEqual([p['name'] for p in d['cast']],['Actor','Other'])
  self.assertEqual(d['directors'][0]['url'],'https://www.csfd.cz/tvurce/1-name/')
 def test_does_not_use_reviews_seo_or_rating_as_synopsis(self):
  self.assertEqual(csfd_details('<meta name="description" content="SEO"><div class="review">User review</div><div class="origin">2020</div>'),{})
 def test_missing_and_duplicate_people(self):
  d=csfd_details('<div><h4>Hraj\u00ed:</h4><a href="/tvurce/2/">A</a><a href="/tvurce/2/">A</a></div>')
  self.assertEqual(len(d['cast']),1)
  self.assertNotIn('runtime',d)
