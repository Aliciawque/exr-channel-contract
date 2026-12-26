import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from exr_channel_contract import read_channels, Invalid, MAGIC


def attr(name, kind, payload):
    return name+b"\0"+kind+b"\0"+struct.pack("<i",len(payload))+payload


def header(channels, version=2, payload=None):
    raw = b"".join(name.encode()+b"\0"+struct.pack("<iB3sii", p, linear, b"\0"*3, x, y)
                   for name,p,linear,x,y in channels)+b"\0"
    return struct.pack("<II",MAGIC,version)+attr(b"channels",b"chlist",raw if payload is None else payload)+b"\0"


BASE=[("ViewLayer.Combined.R",1,0,1,1), ("ViewLayer.Depth.Z",2,0,1,1)]


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir=Path(self.temp.name)
        self.ref=self.write("ref", header(BASE))

    def write(self,name,data):
        p=self.dir/name
        p.write_bytes(data)
        return p

    def cli(self,*paths):
        p=subprocess.run([sys.executable,str(Path(__file__).with_name("exr_channel_contract.py")),str(self.ref),*map(str,paths)],capture_output=True,text=True)
        return p.returncode,json.loads(p.stdout)

    def test_order_irrelevant(self):
        self.assertEqual(self.cli(self.write("reordered",header(BASE[::-1])))[0],0)

    def test_missing_and_extra(self):
        missing=self.write("missing",header(BASE[:1]))
        extra=self.write("extra",header(BASE+[("A",1,0,1,1)]))
        code,r=self.cli(missing,extra)
        self.assertEqual(code,1)
        self.assertEqual(r["candidates"][0]["missing"],["ViewLayer.Depth.Z"])
        self.assertEqual(r["candidates"][1]["extra"],["A"])

    def test_descriptor_changes(self):
        c=self.write("change",header([BASE[0],("ViewLayer.Depth.Z",1,1,2,3)]))
        code,r=self.cli(c)
        self.assertEqual(code,1)
        self.assertEqual(r["candidates"][0]["changed"]["ViewLayer.Depth.Z"]["actual"],{"type":"HALF","p_linear":True,"x_sampling":2,"y_sampling":3})

    def test_case_sensitive_name(self):
        c=self.write("case",header([BASE[0],("ViewLayer.depth.Z",2,0,1,1)]))
        self.assertEqual(self.cli(c)[0],1)

    def test_long_names(self):
        p=self.write("long",header([("X"*80,1,0,1,1)],0x402))
        self.assertIn("X"*80,read_channels(p))
        with self.assertRaises(Invalid):
            read_channels(self.write("badlong",header([("X"*80,1,0,1,1)])))

    def test_flags(self):
        for v in (0x202,0x802,0x1002,0x2002,3):
            with self.subTest(v=v):
                self.assertEqual(self.cli(self.write("flag",header(BASE,v)))[0],2)

    def test_duplicate_channel(self):
        self.assertEqual(self.cli(self.write("dup",header(BASE+BASE[:1])))[0],2)

    def test_invalid_descriptor(self):
        for desc in [(9,0,1,1),(1,2,1,1),(1,0,0,1)]:
            self.assertEqual(self.cli(self.write("invalid",header([("A",*desc)])))[0],2)

    def test_trailing_channel_data(self):
        self.assertEqual(self.cli(self.write("trailing",header([],payload=b"\0X")))[0],2)

    def test_truncated_or_missing(self):
        for payload in [b"",header(BASE)[:-2],struct.pack("<II",MAGIC,2)+b"\0"]:
            self.assertEqual(self.cli(self.write("truncated",payload))[0],2)

    def test_oversized_attribute(self):
        p=self.write("huge",struct.pack("<II",MAGIC,2)+b"large\0string\0"+struct.pack("<i",1<<26))
        self.assertEqual(self.cli(p)[0],2)

    def test_error_precedes_mismatch(self):
        self.assertEqual(self.cli(self.write("missing",header(BASE[:1])),self.dir/"absent")[0],2)


if __name__ == "__main__":
    unittest.main()
