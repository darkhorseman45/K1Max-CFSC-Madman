"""Exercise shell script against scratch sysctl files and an existing boot hook."""
import pathlib, subprocess, tempfile, unittest
P=pathlib.Path
ROOT=P(__file__).resolve().parents[1]
class MemoryTune(unittest.TestCase):
    def test_install_idempotent_restore(self):
        with tempfile.TemporaryDirectory() as d:
            p=P(d); boost=p/'boost'; reserve=p/'reserve'; patch=p/'patch.sh'
            boost.write_text('15000\n'); reserve.write_text('1765\n')
            original='#!/bin/sh\n# existing hooks\necho existing\n'
            patch.write_text(original)
            script=(ROOT/'runtime/memory-tune.sh').read_text()
            script=script.replace('/proc/sys/vm/watermark_boost_factor',str(boost)).replace('/proc/sys/vm/min_free_kbytes',str(reserve)).replace('/usr/data/patch.sh',str(patch)).replace('/usr/data/.alliance-memory.',str(p/'.alliance-memory.')).replace('[ "$(id -u)" = 0 ] || fail "Run as root"','true')
            f=p/'test.sh';f.write_text(script)
            def run(a):subprocess.run(['sh',str(f),a],check=True,capture_output=True)
            run('install')
            one=patch.read_text(); self.assertIn('# BEGIN ALLIANCE_LOW_MEMORY_WATERMARK_V1',one)
            self.assertTrue(one.endswith('# existing hooks\necho existing\n'))
            self.assertEqual(boost.read_text(),'0\n');self.assertEqual(reserve.read_text(),'1765\n')
            run('install');self.assertEqual(patch.read_text(),one)
            subprocess.run(['sh','-n',str(patch)],check=True)
            run('restore');self.assertEqual(patch.read_text(),original)
    def test_syntax(self):
        for n in ('memory-tune.sh','boot-hook.sh','start-passive.sh'):
            subprocess.run(['sh','-n',str(ROOT/'runtime'/n)],check=True)
if __name__=='__main__': unittest.main()
