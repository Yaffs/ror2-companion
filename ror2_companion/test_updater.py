import unittest, updater, tempfile, zipfile, hashlib, io
from pathlib import Path
from unittest.mock import patch
class UpdateTests(unittest.TestCase):
 def test_version(self):
  self.assertGreater(updater.version('v0.10.0'),updater.version('0.2.0'))
 def test_install(self):
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w') as z:
   for name in updater.REQUIRED:z.writestr('ror2_companion/'+name,'test')
  data=b.getvalue(); asset={'browser_download_url':'https://example.com','digest':'sha256:'+hashlib.sha256(data).hexdigest()}
  with tempfile.TemporaryDirectory() as d, patch('updater.request',return_value=io.BytesIO(data)):
   p=updater.install('v0.3.0',asset,Path(d))
   self.assertTrue((p/'RoR2Companion.exe').exists())
   self.assertEqual(updater.install('v0.3.0',asset,Path(d)),p)
 def test_bad_digest(self):
  with tempfile.TemporaryDirectory() as d, patch('updater.request',return_value=io.BytesIO(b'bad')):
   with self.assertRaisesRegex(ValueError,'Checksum'):updater.install('v0.3.0',{'browser_download_url':'https://example.com','digest':'sha256:'+'0'*64},Path(d))

 def test_progress_and_size(self):
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w') as z:
   for name in updater.REQUIRED:z.writestr('ror2_companion/'+name,'test')
  data=b.getvalue(); asset={'browser_download_url':'https://example.com','digest':'sha256:'+hashlib.sha256(data).hexdigest(),'size':len(data)}
  events=[]
  with tempfile.TemporaryDirectory() as d, patch('updater.request',return_value=io.BytesIO(data)):
   root=Path(d)
   updater.install('v0.3.0',asset,root,progress=lambda *v:events.append(v))
   phases=[e[0] for e in events]
   self.assertEqual(phases[0],'Downloading')
   self.assertIn('Verifying checksum',phases)
   self.assertIn('Extracting release',phases)
   self.assertEqual(events[-1],('Release installed',1,1,0))
  with tempfile.TemporaryDirectory() as d, patch('updater.request',return_value=io.BytesIO(data)):
   root=Path(d)
   with self.assertRaisesRegex(ValueError,'Incomplete download'):
    updater.install('v0.3.0',dict(asset,size=len(data)+1),root)
   self.assertFalse((root/'versions'/'0.3.0').exists())
