import hashlib
import tempfile
import unittest
from pathlib import Path
import subprocess
import boot_hook as b

SAMPLE = b"""#!/bin/sh
case "$1" in
start)
  echo 'native startup'
  ;;
stop)
  ;;
restart|reload)
  ;;
*)
  exit 1
esac
exit $?
"""
PROBE = """MODEL=CR-K1 Max
SLOT=ota:kernel
MOUNT=/dev/mmcblk0p7 squashfs ro,relatime
P7=307200
P8=307200
ID=K1Max-EXAMPLE
SEED={h}  /bin/seed.sh
HOOK={h}  /usr/deplibs/apps/etc/init.d/S51user
HOOK_EXIST=no
PATCH=ready
""".format(h="a"*64)
class Tests(unittest.TestCase):
    def test_slot_a(self):
        p=b.parse_probe(PROBE)
        self.assertEqual(p["device"],"/dev/mmcblk0p7")
        self.assertEqual(p["capacity"],314572800)
    def test_slot_b(self):
        p=b.parse_probe(PROBE.replace("ota:kernel\n","ota:kernel2\n").replace("/dev/mmcblk0p7","/dev/mmcblk0p8"))
        self.assertEqual(p["device"],"/dev/mmcblk0p8")
    def test_disagree(self):
        with self.assertRaises(RuntimeError): b.parse_probe(PROBE.replace("ota:kernel\n","ota:kernel2\n"))
    def test_unexpected_model(self):
        with self.assertRaises(RuntimeError): b.parse_probe(PROBE.replace("CR-K1 Max","CR-K1"))
    def test_unexpected_size(self):
        with self.assertRaises(RuntimeError): b.parse_probe(PROBE.replace("P7=307200","P7=200000"))
    def test_unexpected_mount(self):
        with self.assertRaises(RuntimeError): b.parse_probe(PROBE.replace("ro,relatime","rw,relatime"))
    def test_duplicate_probe(self):
        with self.assertRaises(RuntimeError): b.parse_probe(PROBE+"SLOT=ota:kernel2\n")
    def test_patch_syntax_and_content(self):
        patched=b.patch_bytes(SAMPLE)
        self.assertEqual(patched.replace(b.INSERT,b""),SAMPLE)
        self.assertEqual(patched.count(b"sh /usr/data/patch.sh"),1)
        self.assertIn(b'"${1:-}" = start',patched)
        subprocess.run(["sh","-n"],input=patched,check=True)
    def test_no_duplicate_hook(self):
        with self.assertRaises(RuntimeError): b.patch_bytes(b.patch_bytes(SAMPLE))
    def test_wrong_script(self):
        for invalid in [SAMPLE.replace(b"exit $?\n",b"exit 0\n"),SAMPLE.replace(b"\n",b"\r\n"),b"#!/bin/sh\nexit $?\n",SAMPLE+b"echo extra\n"]:
            with self.assertRaises(RuntimeError): b.patch_bytes(invalid)
    def test_inventory_preserves_files(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/"a").write_text("data"); (p/"b").symlink_to("a")
            before=b.inventory(p); self.assertEqual(before,b.inventory(p))
            (p/"a").write_text("changed"); self.assertNotEqual(before,b.inventory(p))
    def test_manifest_rejects_tampered_image(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); (p/"deplibs-original.img").write_bytes(b"original"); (p/"deplibs-modified.img").write_bytes(b"modified")
            b.atomic_json(p/"manifest.json",{"original_sha256":b.sha(p/"deplibs-original.img"),"modified_sha256":"0"*64})
            with self.assertRaises(RuntimeError): b.load_manifest(p)

if __name__=="__main__":unittest.main()
