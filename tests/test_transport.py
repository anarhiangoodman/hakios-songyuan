import pathlib,sys,tempfile,unittest,subprocess,os
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'tools'))
from transport import Device
class Transport(unittest.TestCase):
 def test_adb_daemon_diagnostics_do_not_change_identity(self):
  with tempfile.TemporaryDirectory() as d:
   with patch("transport.fcntl.flock"):
    dev=Device(d)
   with patch.dict(os.environ,{'ANDROID_SERIAL':'test'}),patch('transport.subprocess.run',return_value=subprocess.CompletedProcess([],0,b'songyuan\n',b'* daemon started successfully\n')):
    self.assertEqual(dev.adb('shell','getprop','ro.product.device').strip(),'songyuan')
   dev.lock.close()
if __name__=='__main__':unittest.main()
