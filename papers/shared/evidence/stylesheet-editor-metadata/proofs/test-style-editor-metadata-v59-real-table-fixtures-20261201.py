"""Check real stylesheet metadata and visible-style negative controls with frozen v59."""
import importlib.util,json,zipfile,hashlib
from pathlib import Path
BASE=Path("J:/deltasieve-work/post-icde2027/paper-aligned")
spec=importlib.util.spec_from_file_location("bounded",BASE/"run-pfas-resave-before-shrink-20261201.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
m.ROOT=Path("G:/deltasieve-work/post-icde2027/style-editor-metadata-v59-real-table-fixtures-20261201")
assert not m.ROOT.exists();m.ROOT.mkdir();(m.ROOT/"temp").mkdir()
old=Path("G:/deltasieve-work/post-icde2027/case5909-style-root-metadata-fixtures-20261201")
for name in ["before","saved"]:(m.ROOT/(name+".xlsx")).write_bytes((old/(name+".xlsx")).read_bytes())
for name,source,replacement in [("font-negative",b'<sz val="11"/>',b'<sz val="12"/>'),("known-fonts-negative",b'x14ac:knownFonts="1"',b'x14ac:knownFonts="0"')]:
    with zipfile.ZipFile(old/"saved.xlsx") as z,zipfile.ZipFile(m.ROOT/(name+".xlsx"),"w",compression=zipfile.ZIP_DEFLATED) as out:
        for item in z.infolist():
            data=z.read(item.filename)
            if item.filename=="xl/styles.xml":
                assert source in data;data=data.replace(source,replacement,1)
            out.writestr(item,data)
for name in ["saved","font-negative","known-fonts-negative"]:
    m.run_bounded(["D:/DSV2/runtime-style-editor-metadata-v59-20261201/deltasieve.exe","regression","inspect-candidates","--left",str(m.ROOT/"before.xlsx"),"--right",str(m.ROOT/(name+".xlsx")),"--sample-limit","3"],m.ROOT/(name+".json"),timeout=300)
print(str(m.ROOT),flush=True)
