"""List the methods that construct a given class, and decompile them.

Usage: apk_ctor.py EXTRACTED_APK_DIR CLASS_DESCRIPTOR
"""
import sys
from pathlib import Path
from loguru import logger
logger.remove()
from androguard.core.dex import DEX
from androguard.core.analysis.analysis import Analysis
from androguard.decompiler.decompile import DvMethod

root = Path(sys.argv[1])
dx = Analysis()
for p in sorted(root.glob("classes*.dex")):
    dx.add(DEX(p.read_bytes()))
dx.create_xref()
for m in dx.find_methods(classname=sys.argv[2].replace("$", r"\$"), methodname="^<init>$"):
    for cls, meth, _ in m.get_xref_from():
        print("// constructed in", cls.name, meth.name)
        dv = DvMethod(meth if hasattr(meth, "get_method") else dx.get_method_analysis(meth))
        dv.process()
        print(dv.get_source())
