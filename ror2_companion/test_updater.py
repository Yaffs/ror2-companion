import unittest, updater, tempfile, zipfile, hashlib, io
from pathlib import Path
from unittest.mock import patch
class UpdateTests(unittest.TestCase):
 def test_version(self):
  self.assertGreater(updater.version('v0.10.0'),updater.version('0.2.0'))
 def test_install(self):
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w') as z:
   for name in ('app.py','engine.py','Launch.bat','updater.py'):z.writestr('ror2_companion/'+name,'test')
  data=b.getvalue(); asset={'browser_download_url':'https://example.com','digest':'sha256:'+hashlib.sha256(data).hexdigest()}
  with tempfile.TemporaryDirectory() as d, patch('updater.request',return_value=io.BytesIO(data)):
   self.assertTrue((updater.install('v0.3.0',asset,Path(d))/'app.py').exists())
 def test_bad_digest(self):
  with tempfile.TemporaryDirectory() as d, patch('updater.request',return_value=io.BytesIO(b'bad')):
   with self.assertRaisesRegex(ValueError,'Checksum'):updater.install('v0.3.0',{'browser_download_url':'https://example.com','digest':'sha256:'+'0'*64},Path(d))
