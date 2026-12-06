import io,json,os,tempfile,unittest
from pathlib import Path
from worker_guard import validated_result,read_regular
from sandbox.worker_command import build
class WorkerGuardTests(unittest.TestCase):
 def test_safe_result(self):
  with tempfile.TemporaryDirectory() as t:
   a=Path(t)/'out';m=Path(t)/'meta';a.write_bytes(b'%PDF-example');m.write_text(json.dumps({'name':'result.pdf','mime':'application/pdf'}));self.assertEqual(validated_result(a,m,100)[1],'result.pdf')
   for info in [{'name':'../x.pdf','mime':'application/pdf'},{'name':'result.pdf','mime':'text/html'},{'name':'result.png','mime':'image/png'}]:
    m.write_text(json.dumps(info));self.assertRaises(ValueError,validated_result,a,m,100)
 def test_symlink_hardlink_size(self):
  with tempfile.TemporaryDirectory() as t:
   a=Path(t)/'out';a.write_bytes(b'abc');self.assertRaises(ValueError,read_regular,a,2);b=Path(t)/'link';b.symlink_to(a);self.assertRaises(OSError,read_regular,b,100);b.unlink();os.link(a,b);self.assertRaises(ValueError,read_regular,a,100)
 def test_container_command(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t);(p/'input').write_bytes(b'123');(p/'options').write_text('{}');cmd=build('sha256:'+'a'*64,p,'inspect',1000,1000,'nova-job-1')
   for flag in ('--network=none','--read-only','--cap-drop=ALL','--pull=never','--security-opt=no-new-privileges:true','--pids-limit=64'):self.assertIn(flag,cmd)
   self.assertRaises(ValueError,build,'latest',p,'inspect',1000,1000,'nova-job-1');self.assertRaises(ValueError,build,'sha256:'+'a'*64,p,'inspect',0,1000,'nova-job-1')
   (p/'extra').write_text('x');self.assertRaises(ValueError,build,'sha256:'+'a'*64,p,'inspect',1000,1000,'nova-job-1')
