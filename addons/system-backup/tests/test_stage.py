import importlib.util, runpy,tempfile,unittest,hashlib,stat
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
class FreshStage(unittest.TestCase):
    def test_stage_exact(self):
        stage22=runpy.run_path(str(ROOT/'addons/direct-update/stage-u22.py'))
        stage23=runpy.run_path(str(ROOT/'addons/system-backup/stage-u23.py'))
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp);g=p/'guppy';g.mkdir()
            stage22['build'](g)
            w=g/'update-center-tool';w.mkdir();(g/'update-center.py').rename(w/'update-center.py')
            stage23['stage'](g)
            import zipfile,json
            with zipfile.ZipFile(ROOT/'addons/system-backup/ui-update.zip') as z:rows=json.loads(z.read('update-plan.json'))['files']
            for n,x in rows.items():self.assertEqual(sha(w/n if n=='update-center.py' else g/n),x['new'])
            helper=g/'backup-tool';self.assertEqual(stat.S_IMODE(helper.stat().st_mode),0o700)
            for x in helper.iterdir():
                self.assertEqual(stat.S_IMODE(x.stat().st_mode),0o600)
                self.assertEqual(sha(x),sha(ROOT/'addons/system-backup/backup-tool'/x.name))
            with self.assertRaises(RuntimeError):stage23['stage'](g)
if __name__=='__main__':unittest.main()
