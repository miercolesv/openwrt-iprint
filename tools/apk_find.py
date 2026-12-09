"""Find and decompile the classes in an APK's dex files that reference given strings.

Usage: apk_find.py EXTRACTED_APK_DIR [STRING...] [--dump CLASS_DESCRIPTOR ...]
"""
import sys
from pathlib import Path

from loguru import logger
logger.remove()

from androguard.core.dex import DEX
from androguard.core.analysis.analysis import Analysis
from androguard.decompiler.decompile import DvClass

root = Path(sys.argv[1])
argv = sys.argv[2:]
dumps = []
if "--dump" in argv:
    i = argv.index("--dump")
    dumps = argv[i + 1:]
    argv = argv[:i]
needles = argv

dexes = [DEX(p.read_bytes()) for p in sorted(root.glob("classes*.dex"))]
dx = Analysis()
for d in dexes:
    dx.add(d)
dx.create_xref()

for needle in needles:
    for s in dx.find_strings(needle):
        print(f"string {s.get_value()!r}")
        for cls, meth in s.get_xref_from():
            print(f"   used in {cls.name} -> {meth.name}")

for name in dumps:
    for d in dexes:
        for c in d.get_classes():
            if c.get_name() == name:
                dv = DvClass(c, dx)
                dv.process()
                print(dv.get_source())
