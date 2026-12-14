# -*- coding: utf-8 -*-
"""TAM THOI: va loi flet-cli 1.1.2 (win_utils.py dong 149) —
open(exe_path, "ab", encoding="utf-8") -> ValueError vi mo file
binary khong nhan encoding. Loi chay MOI LAN `flet pack` tren
Windows (ham update_flet_view_version_info goi vo dieu kien),
khong phai do code app. Bo file nay khi len ban flet da sua loi.

PHAI chay bang dung Python da `pip install flet` (vd: trong
workflow, buoc `run: python patch-flet-cli.py` dung shell mac
dinh, cung Python voi buoc pip install). Khong dung `shell:
python` — shell do dung Python khac, khong co flet_cli.
Chu y: flet_cli la namespace package (khong co __init__.py)
nen flet_cli.__file__ la None — tim duong dan qua __path__."""
import pathlib
import sys

try:
    import flet_cli
except ImportError:
    raise SystemExit("khong thay flet_cli — chay bang dung Python da pip install flet==1.1.2")

goc = pathlib.Path(list(flet_cli.__path__)[0])
p = goc / "__pyinstaller" / "win_utils.py"
t = p.read_text(encoding="utf-8")
bug = 'open(exe_path, "ab", encoding="utf-8")'
fix = 'open(exe_path, "ab")'
if bug in t:
    p.write_text(t.replace(bug, fix), encoding="utf-8")
    print("patched flet-cli win_utils.py (binary mode + encoding bug)")
elif fix in t:
    print("flet-cli win_utils.py already fixed upstream, nothing to patch")
else:
    raise SystemExit("flet-cli win_utils.py: khong thay dong loi can patch — kiem tra lai phien ban flet")
