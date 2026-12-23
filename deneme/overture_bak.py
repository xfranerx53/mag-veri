#!/usr/bin/env python3
"""Deneme: Overture Maps 'places' — kategori listesi, Türkiye toplamı, örnek satırlar."""
import duckdb, json, os
rel = "2026-12-16.0"
P = f"s3://overturemaps-us-west-2/release/{rel}/theme=places/type=place/*"
con = duckdb.connect("/tmp/o.db")
con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2'; SET memory_limit='6GB';")
q = lambda s: con.execute(s).fetchall()
LAT, LON = 41.07016, 28.28495
con.execute(f"""CREATE TABLE t AS SELECT id, names.primary AS ad, basic_category AS bk, taxonomy.primary AS kat, taxonomy.hierarchy AS hiy, taxonomy.alternates AS alt,
 confidence AS guven, operating_status AS durum, phones, emails, websites, socials, addresses[1] AS adr, brand.names.primary AS marka,
 list_distinct(list_transform(sources, x -> x.dataset)) AS kaynak, list_max(list_transform(sources, x -> x.update_time)) AS gunc,
 (bbox.ymin+bbox.ymax)/2 AS lat, (bbox.xmin+bbox.xmax)/2 AS lon
 FROM read_parquet('{P}', hive_partitioning=1)
 WHERE bbox.xmin BETWEEN 25.6 AND 44.9 AND bbox.ymin BETWEEN 35.7 AND 42.2 AND addresses[1].country='TR'""")
print("TÜRKİYE toplam:", q("SELECT count(*), count(*) FILTER (len(phones)>0), count(*) FILTER (len(emails)>0), count(*) FILTER (len(websites)>0) FROM t"))
print("durum:", q("SELECT durum, count(*) FROM t GROUP BY 1 ORDER BY 2 DESC"))
print("kaynak:", q("SELECT unnest(kaynak) k, count(*) FROM t GROUP BY 1 ORDER BY 2 DESC"))
print("güven dağılımı:", q("SELECT floor(guven*10)/10 g, count(*), count(*) FILTER (len(phones)>0) FROM t GROUP BY 1 ORDER BY 1"))
os.makedirs("cikti", exist_ok=True)
con.execute("COPY (SELECT kat, any_value(bk) bk, any_value(hiy) hiy, count(*) n, count(*) FILTER (len(phones)>0) tel FROM t GROUP BY kat ORDER BY n DESC) TO 'cikti/kategoriler.json' (FORMAT JSON, ARRAY true)")
con.execute(f"COPY (SELECT * FROM t WHERE abs(lon-{LON})<0.36 AND abs(lat-{LAT})<0.27) TO 'cikti/silivri30.json' (FORMAT JSON, ARRAY true)")
print("30 km kutusu:", q(f"SELECT count(*), count(*) FILTER (len(phones)>0) FROM t WHERE abs(lon-{LON})<0.36 AND abs(lat-{LAT})<0.27"))
for r in q("SELECT kat, count(*) n, count(*) FILTER (len(phones)>0) FROM t GROUP BY 1 ORDER BY 2 DESC LIMIT 60"): print("  ", r)
