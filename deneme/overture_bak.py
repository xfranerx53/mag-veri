#!/usr/bin/env python3
"""Deneme: Overture Maps 'places' verisi Türkiye'de ne kadar işletme ve telefon içeriyor?"""
import duckdb, json, re, urllib.request, sys, collections
def al(u):
    req = urllib.request.Request(u, headers={"User-Agent": "mag-veri-deneme/1.0"})
    return urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
rel = None
try:
    x = al("https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/?list-type=2&prefix=release/&delimiter=/")
    rels = re.findall(r"<Prefix>release/([0-9][^/<]+)/</Prefix>", x)
    print("sürümler:", rels[-6:])
    rel = sorted(rels)[-1]
except Exception as e:
    print("liste hatası:", e)
try:
    c = json.loads(al("https://stac.overturemaps.org/catalog.json"))
    print("stac latest:", c.get("latest"))
    rel = rel or c.get("latest")
except Exception as e:
    print("stac hatası:", e)
print("kullanılan sürüm:", rel)
P = f"s3://overturemaps-us-west-2/release/{rel}/theme=places/type=place/*"
con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial; SET s3_region='us-west-2';")
print("ŞEMA")
for r in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{P}', hive_partitioning=1) LIMIT 1").fetchall():
    print("  ", r[0], "::", str(r[1])[:300])
LAT, LON = 41.07016, 28.28495
con.execute(f"""CREATE TABLE s AS SELECT * FROM read_parquet('{P}', hive_partitioning=1)
 WHERE bbox.xmin BETWEEN {LON-0.7} AND {LON+0.9} AND bbox.ymin BETWEEN {LAT-0.35} AND {LAT+0.35}""")
print("Silivri çevresi (geniş kutu):", con.execute("SELECT count(*) FROM s").fetchone())
q = lambda s: con.execute(s).fetchall()
print("dar kutu ~12 km:", q(f"SELECT count(*), count(*) FILTER (len(phones)>0), count(*) FILTER (len(emails)>0), count(*) FILTER (len(websites)>0), count(*) FILTER (len(socials)>0) FROM s WHERE abs(bbox.xmin-{LON})<0.145 AND abs(bbox.ymin-{LAT})<0.11"))
print("kategori (dar):")
for r in q(f"SELECT categories.primary c, count(*) n, count(*) FILTER (len(phones)>0) t FROM s WHERE abs(bbox.xmin-{LON})<0.145 AND abs(bbox.ymin-{LAT})<0.11 GROUP BY 1 ORDER BY 2 DESC LIMIT 90"):
    print("  ", r)
print("örnek:")
for r in q(f"SELECT names.primary, categories.primary, confidence, phones, emails, websites, addresses[1].freeform, addresses[1].locality FROM s WHERE abs(bbox.xmin-{LON})<0.03 AND abs(bbox.ymin-{LAT})<0.02 LIMIT 40"):
    print("  ", r)
