import pathlib,plistlib,subprocess,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'hackios-xnu-userland/userland/mkjobs.py'
class CachedJob(unittest.TestCase):
 def test_stock_cache_service_is_kept_and_invalid_sources_refused(self):
  with tempfile.TemporaryDirectory() as td:
   root=pathlib.Path(td);src=root/'ios';out=root/'jobs'
   cache=src/'System/Library/xpc/launchd.plist';cache.parent.mkdir(parents=True)
   (src/'System/Library/LaunchDaemons').mkdir(parents=True)
   exe=src/'usr/libexec/dmd';exe.parent.mkdir(parents=True);exe.write_bytes(b'fixture')
   job={'Label':'com.apple.dmd','ProgramArguments':['/usr/libexec/dmd'],'UserName':'mobile','RunAtLoad':False,'MachServices':{'com.apple.dmd':True},'LaunchEvents':{'vendor':{'event':True}}}
   def run(jobs):
    cache.write_bytes(plistlib.dumps({'LaunchDaemons':jobs}));return subprocess.run(['python3',SCRIPT,src,out,'com.apple.dmd'],capture_output=True)
   self.assertEqual(run({'/cache-only.plist':job}).returncode,0)
   actual=plistlib.loads((out/'com.apple.dmd.plist').read_bytes())
   for k,v in job.items():self.assertEqual(actual[k],v)
   self.assertEqual(actual['StandardErrorPath'],'/dev/console')
   for jobs in [{},{'one':job,'two':job},{'one':dict(job,Disabled=True)},{'one':dict(job,MachServices={})}]:self.assertNotEqual(run(jobs).returncode,0)
   exe.unlink();self.assertNotEqual(run({'one':job}).returncode,0)
if __name__=='__main__':unittest.main()
