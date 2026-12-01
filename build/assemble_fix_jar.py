"""Build the NullType-fix test bundle from the current Spark 3.2.1 bundle.

Copies every entry of the current jar unchanged, except:
  linux/amd64/libgluten.so, linux/amd64/libvelox.so  -> rebuilt with the Velox UNKNOWN first/last backport
  gluten-build-info.properties                        -> adds velox_branch/velox_revision/velox_patch

usage: python assemble_fix_jar.py <current.jar> <dir with new .so files> <out.jar>
"""
import os
import sys
import zipfile

current, so_dir, out = sys.argv[1:4]
REPLACE = {f"linux/amd64/{n}": os.path.join(so_dir, n) for n in ("libgluten.so", "libvelox.so")}
INFO = "gluten-build-info.properties"
EXTRA_INFO = (
    "velox_branch=oap-project/velox@gluten-1.5.0\n"
    "velox_revision=657a00386d35c53a7828544f9d35af35b1aa42c7\n"
    "velox_patch=facebookincubator/velox@2cd961b5b22998e8c8d3cdfd9ca0c9a5ffbee81d (PR 19524, UNKNOWN in Spark first/last)\n"
)

with zipfile.ZipFile(current) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
    for info in src.infolist():
        name = info.filename
        if name in REPLACE:
            with open(REPLACE[name], "rb") as f:
                data = f.read()
            print(f"replaced {name}: {info.file_size} -> {len(data)} bytes")
        elif name == INFO:
            lines = [l for l in src.read(name).decode().splitlines(True)
                     if not l.startswith(("velox_branch=", "velox_revision="))]
            data = ("".join(lines).rstrip("\n") + "\n" + EXTRA_INFO).encode()
        else:
            data = src.read(name)
        dst.writestr(info, data)
    missing = set(REPLACE) - set(src.namelist())
    assert not missing, missing
print(f"wrote {out}")
