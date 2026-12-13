"""Offline unit tests for songyuan firmware manifest validation and MAC parsing."""
import importlib.util
import pathlib
import stat
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('assemble_songyuan', ROOT / 'tools/assemble-songyuan.py')
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


class AssembleSongyuanTest(unittest.TestCase):
    def test_parse_permanent_mac(self):
        self.assertEqual(MOD.parse_permanent_mac('Permanent address: 00:11:22:33:44:55\n'), '00:11:22:33:44:55')
        self.assertEqual(MOD.parse_permanent_mac('00:11:22:33:44:55\n'), '00:11:22:33:44:55')
        with self.assertRaises(ValueError):
            MOD.parse_permanent_mac('00:00:00:00:00:00')
        with self.assertRaises(ValueError):
            MOD.parse_permanent_mac('ff:ff:ff:ff:ff:ff')
        with self.assertRaises(ValueError):
            MOD.parse_permanent_mac('line1\nline2')

    def test_private_file_mode_and_firmware_validation(self):
        with tempfile.TemporaryDirectory() as td:
            d = pathlib.Path(td)
            mac = d / 'wifi-mac.txt'
            MOD.write_private_file(mac, '00:11:22:33:44:55\n')
            self.assertEqual(stat.S_IMODE(mac.stat().st_mode), 0o600)
            with self.assertRaises(SystemExit):
                MOD.validate_firmware_dir(d)
            for _, rel in (*MOD.GPU_FILES, *MOD.IRIS_FILES, *MOD.CAMERA_FILES, *MOD.PARTITIONS):
                p = d / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b'fw')
            summary = MOD.validate_firmware_dir(d)
            self.assertIn('gen80200_zap.mbn', summary)
            self.assertIn('vpu40_2v.mbn', summary)
            self.assertIn('modem_a.img.gz', summary)
            self.assertIn('camera/com.qti.sensormodule.songyuan_wide_a.bin', summary)


if __name__ == '__main__':
    unittest.main()
