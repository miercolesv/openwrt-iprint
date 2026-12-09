"""List callers of methods whose name matches a regex, and dex strings matching a regex.

Usage: apk_xref.py EXTRACTED_APK_DIR METHOD_REGEX [STRING_REGEX]
"""
import sys
from pathlib import Path
from loguru import logger
logger.remove()
from androguard.core.dex import DEX
from androguard.core.analysis.analysis import Analysis

root = Path(sys.argv[1])
dx = Analysis()
for p in sorted(root.glob("classes*.dex")):
    dx.add(DEX(p.read_bytes()))
dx.create_xref()
for m in dx.find_methods(methodname=sys.argv[2]):
    print("method", m.full_name)
    for cls, meth, _ in m.get_xref_from():
        print("   called from", cls.name, meth.name)
if len(sys.argv) > 3:
    for s in dx.find_strings(sys.argv[3]):
        print("string", repr(s.get_value())[:100])
        for cls, meth in s.get_xref_from():
            print("   used in", cls.name, meth.name)
