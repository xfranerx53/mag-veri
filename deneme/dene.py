#!/usr/bin/env python3
"""Deneme: yayındaki OpenStreetMap kareleri + yeni Overture parçası → küçük bir site (yalnız Silivri çevresi) üretip ölçer."""
import gzip, json, math, os, shutil, sys, urllib.request, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import build as B, overture as ov
U = "https://xfranerx53.github.io/mag-veri/data/"
def al(p):
    d = urllib.request.urlopen(urllib.request.Request(U + p, headers={"User-Agent": "mag-veri-deneme"}), timeout=60).read()
    return json.loads(gzip.decompress(d) if d[:2] == b"\x1f\x8b" else d)
LAT, LON = 41.07016, 28.28495
bk = "8_5"
idx = al(f"w/i/{bk}.json")["t"]
osm = []
for k in idx:
    s, ij = k.split("/"); i, j = map(int, ij.split("_")); S = int(s)
    if i * S <= B.a10(LAT + .5) and i * S + S - 1 >= B.a10(LAT - .5) and j * S <= B.a10(LON + .8) and j * S + S - 1 >= B.a10(LON - .6):
        osm += al(f"w/t/{k}.json.gz")
yer = []
for a in (-.5, 0, .5):
    for b in (-.6, 0, .6):
        try: yer += al(f"w/y/{B.a10(LAT+a)//8}_{B.a10(LON+b)//8}.json.gz")
        except Exception as e: print("yer", e)
print("OSM kaydı:", len(osm), "yer adı:", len(yer))
# yalnız bu çevre için parçaları yeniden kur
v = [json.loads(x) for x in gzip.open(f"parca/ov-tr/{bk}.jsonl.gz", "rt", encoding="utf-8")]
print("blokta ek kayıt:", len(v))
# en kalabalık kareler
c = collections.Counter((B.a10(r[2]), B.a10(r[3])) for r in v)
print("en kalabalık 0,1° kareler (ek veri):", c.most_common(6))
top = [r for r in v if (B.a10(r[2]), B.a10(r[3])) == c.most_common(1)[0][0]]
print("en kalabalık karenin sıkıştırılmış boyu (KB):", len(gzip.compress(json.dumps(top, ensure_ascii=False, separators=(",", ":")).encode(), 9)) // 1024)
v2 = [r for r in v if abs(r[2] - LAT) < .5 and abs(r[3] - LON) < .7]
shutil.rmtree("parca"); os.makedirs("parca/osm"); os.makedirs("parca/ov-tr")
def yaz(k, l):
    with gzip.open(f"parca/{k}/{bk}.jsonl.gz", "wt", encoding="utf-8") as f:
        for r in l: f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
yaz("osm", [y + [""] for y in {(tuple(y)): y for y in yer}.values()] + osm); yaz("ov-tr", v2)
bugun = "2026-12-23"
json.dump({"kod": "osm", "ad": "Avrupa (Türkiye dahil)", "adet": len(osm), "yer": len(yer), "tarih": "2026-12-16"}, open("parca/osm/_ozet.json", "w"))
json.dump({"kod": "ov-tr", "ad": ov.AD, "adet": len(v2), "yer": 0, "tarih": bugun, "tel": sum(1 for r in v2 if r[4])}, open("parca/ov-tr/_ozet.json", "w"))
os.environ["KISMI"] = "1"
B.birlestir()
# birleşmiş sonuçta fabrika çevresi
son = {}
for d, _, fs in os.walk("site/data/w/t"):
    for f in fs:
        for r in json.loads(gzip.open(os.path.join(d, f), "rt", encoding="utf-8").read()): son[r[8]] = r
for km in (5, 12, 30):
    y = [r for r in son.values() if ov.mesafe_km(LAT, LON, r[2], r[3]) <= km]
    o = [r for r in osm if ov.mesafe_km(LAT, LON, r[2], r[3]) <= km]
    print(f"{km} km: ÖNCE {len(o)} işletme / {sum(1 for r in o if r[4])} telefon → SONRA {len(y)} işletme / {sum(1 for r in y if r[4])} telefon / {sum(1 for r in y if r[9])} e-posta")
es = [r for r in son.values() if r[8][0] != "v" and len(r) >= 12]
print("eşleşen örnekler:"); [print("  ", r) for r in es[:25]]
