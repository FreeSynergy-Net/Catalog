# Offline test of gen_catalog.py: native packages (rpm, deb, exe) come out with the right platform; unsigned ones are left out.
# Run: python3 -I scripts/test_gen_catalog.py
import importlib.util, sys
spec = importlib.util.spec_from_file_location("g", __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "gen_catalog.py")); g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
names = ["fs-store-0.0.9-linux-x86_64.tar.gz","fs-store-0.0.9-1.x86_64.rpm","fs-store-0.0.9-1.aarch64.rpm","fs-store_0.0.9-1_amd64.deb","fs-store_0.0.9-1_arm64.deb","fs-store-0.0.9-windows-x86_64-setup.exe","fs-store-0.0.9-windows-x86_64.zip","SHA256SUMS.txt"]
assets = [{"name": n, "browser_download_url": "https://x/"+n} for n in names] + [{"name": n+".asc", "browser_download_url": "https://x/"+n+".asc"} for n in names[:-3]+[names[5]]]
g.gh = lambda path: {"tag_name": "v0.0.9", "draft": False, "assets": assets}
g.repo_file = lambda *_: None
g.sums = lambda r: {n: "ab" for n in names}
x = g.entry({"repo": "FreeSynergy-Net/fs-store", "tag": "v0.0.9", "asset": "fs-store-{version}-linux-x86_64.tar.gz", "id": "fs-store", "name": "S", "summary": "s"})
import re
assert sorted(re.findall(r'platform="([^"]+)" fs-format="([^"]+)"', x)) == sorted([("aarch64-linux-gnu","rpm"),("x86_64-linux-gnu","rpm"),("x86_64-windows-msvc","exe"),("x86_64-linux-gnu","deb"),("aarch64-linux-gnu","deb")])
print("ok")

# declared fields: derived from the package's own commands.json, written as fs:fields.<kind> (components only); `uses` as fs:uses.<module>
commands = '{"commands": [{"capability": "mail.create", "params": [{"path": "address", "type": "text"}, {"path": "password", "type": "secret"}]}, {"capability": "mail.send", "params": [{"path": "password", "type": "secret"}]}]}'
g.repo_file = lambda repo, ref, path: commands if path == "catalog/commands.json" else None
assert g.declared_fields({"id": "m", "repo": "r", "tag": "v1"}) == {"mail": [("address", "text"), ("password", "secret")]}
y = g.entry({"repo": "FreeSynergy-Net/fs-store", "tag": "v0.0.9", "asset": "fs-store-{version}-linux-x86_64.tar.gz", "id": "fs-store", "name": "S", "summary": "s", "kind": "component", "uses": {"vault": ["mail"]}})
assert '<value key="fs:fields.mail">address:text,password:secret</value>' in y and '<value key="fs:uses.vault">mail</value>' in y
z = g.entry({"repo": "FreeSynergy-Net/fs-store", "tag": "v0.0.9", "asset": "fs-store-{version}-linux-x86_64.tar.gz", "id": "fs-store", "name": "S", "summary": "s"})
assert "fs:fields." not in z
print("declared ok")
