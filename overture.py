#!/usr/bin/env python3
"""MAG veri — Türkiye ek işletme katmanı (Overture Maps "places", ücretsiz ve anahtarsız).

OpenStreetMap'te Türkiye'deki esnafın çoğu yok, olanların da telefonu yazmıyor. Overture (Meta, Microsoft, Foursquare,
AllThePlaces ortak açık verisi) Türkiye'de ~2 milyon yer, ~1,3 milyon telefon içerir. Buradan yalnızca bizim sektörlerimize
giren işletmeler alınır ve `parca/ov-tr/` altına build.py'nin bölge parçalarıyla aynı düzende yazılır.

  python3 overture.py            -> en son sürümü indirir, süzer, parca/ov-tr/ üretir

Satır: [ad, sektör, enlem, boylam, telefon, web, adres, ilçe/il, "v"+kimlik, e-posta, sosyal, güven]
  sosyal: "i:kullanici" (Instagram) ya da "f:sayfa" (Facebook) • güven: 0-100 (Overture'un "bu işletme gerçekten var" puanı)

Lisans: CDLA-Permissive-2.0 (Meta, Microsoft), Apache-2.0 (Foursquare), CC0 (AllThePlaces) — © Overture Maps Foundation, overturemaps.org
"""
import collections, datetime, gzip, json, math, os, re, shutil, sys, time, urllib.request

KOK = os.path.dirname(os.path.abspath(__file__))
PARCA = os.path.join(KOK, "parca")
KOD, AD = "ov-tr", "Türkiye ek veri (Overture)"
BLOK = 48
GUVEN_ALT = 0.25


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ---------------------------------------------------------------- yazı sadeleştirme
_CEV = str.maketrans("İIıŞşĞğÜüÖöÇçÂâÎîÛû", "iiissgguuooccaaiiuu")


def duz(s):
    """Küçük harf + Türkçe harfsiz (karşılaştırma için)."""
    return (s or "").translate(_CEV).lower()


def anahtar(s):
    """Aynı işletmeyi tanımak için ad anahtarı: harf ve rakam, genel sözcükler atılmış."""
    t = [w for w in re.split(r"[^a-z0-9]+", duz(s)) if w and w not in GENEL]
    return "".join(t) or re.sub(r"[^a-z0-9]", "", duz(s))


GENEL = set("ve san tic ltd sti as a s limited sirketi anonim sanayi ticaret gida subesi sube silivri istanbul".split())


# ---------------------------------------------------------------- sektör eşlemesi
KAT = {}


def _k(sek, adlar):
    for a in adlar.split():
        KAT[a] = sek


_k("market", "grocery_store convenience_store superstore organic_grocery_store food_and_beverage_store international_grocery_store asian_grocery_store specialty_grocery_store supermarket")
_k("toptan", "warehouse_club_store wholesaler wholesale_store food_distributor wholesale_grocer b2b_food_products food_beverage_distributor meat_wholesaler restaurant_wholesale fruits_and_vegetables_wholesaler seafood_wholesaler beverage_supplier distribution_service importer_and_exporter")
_k("manav", "produce_store fruits_and_vegetables fruit_and_vegetable_store greengrocer")
_k("pazar", "farmers_market public_market market_stall")
_k("kasap", "butcher_shop meat_shop halal_butcher")
_k("balik", "fishmonger seafood_market")
_k("firin", "bakery bagel_shop pretzels")
_k("pastane", "dessert_shop patisserie_cake_shop cake_shop candy_store chocolatier cupcake_shop donuts donut_shop pastry_shop macarons pie_shop desserts_restaurant")
_k("dondurma", "ice_cream_shop frozen_yogurt_shop gelato shaved_ice_shop ice_cream_and_frozen_yoghurt")
_k("sarkuteri", "delicatessen cheese_shop dairy_store deli")
_k("aktar", "herb_and_spice_store herbs_and_spices spice_store tea_store honey_store health_food_store specialty_foods_store coffee_and_tea_supplies")
_k("icecek", "water_store beverage_store bottled_water_company water_supplier")
_k("bufe", "tobacco_shop liquor_store kiosk smoke_and_vape_store")
_k("durum", "doner_kebab_restaurant fast_food_restaurant burger_restaurant chicken_restaurant sandwich_shop food_truck_stand food_stand falafel_restaurant meatball_restaurant kebab_restaurant hot_dog_restaurant chicken_wings_restaurant food_court fish_and_chips_restaurant")
_k("pide", "pizza_restaurant pizza_delivery_service")
_k("kafe", "cafe coffee_shop tea_room cafeteria coffee_roastery internet_cafe hookah_bar smoothie_juice_bar bubble_tea_shop juice_bar")
_k("restoran", "restaurant turkish_restaurant steakhouse seafood_restaurant barbecue_restaurant breakfast_and_brunch_restaurant diner buffet_restaurant soup_restaurant middle_eastern_restaurant mediterranean_restaurant comfort_food_restaurant italian_restaurant theme_restaurant caterer american_restaurant asian_restaurant european_restaurant food_and_drink salad_bar vegetarian_restaurant sushi_restaurant japanese_restaurant chinese_restaurant greek_restaurant mexican_restaurant arabian_restaurant syrian_restaurant lebanese_restaurant gastropub bistro brasserie")
_k("otel", "hotel bed_and_breakfast resort motel hostel inn lodging guest_house country_house")
_k("giyim", "clothing_store womens_clothing_store mens_clothing_store childrens_clothing_store fashion_boutique fashion_and_apparel_store bridal_shop lingerie_store sportswear_store custom_clothing_store tshirt_store maternity_store denim_store hat_store uniform_store formal_wear_store leather_goods_store clothing_company womens_fashion fashion fabric_store")
_k("ayakkabi", "shoe_store luggage_store handbag_store fashion_accessories_store sneaker_store")
_k("kozmetik", "cosmetics_and_fragrance_store beauty_supply_store beauty_product_supplier perfume_store cosmetic_products_supplier")
_k("kirtasiye", "bookstore office_supply_store stationery_store school_supply_store used_bookstore art_supply_store")
_k("hediye", "toy_store gift_shop souvenir_store flowers_and_gifts_store party_supply_store arts_crafts_and_hobby_store hobby_shop")
_k("kuyumcu", "jewelry_store watch_store gold_buyer")
_k("elektronik", "electronics_store mobile_phone_store computer_store appliance_store video_game_store mobile_phone_accessories")
_k("mobilya", "furniture_store mattress_store carpet_store linen_store lighting_store window_treatment_store curtain_store home_decor_store bedding_and_bath_store kitchen_and_bath")
_k("zuccaciye", "home_goods_store kitchen_supply_store housewares tableware_supplier restaurant_equipment_and_supply")
_k("cicek", "florist nursery_and_gardening_store garden_center plant_nursery")
_k("pet", "pet_store aquarium_store pet_supply_store")
_k("spor", "sporting_goods_store outdoor_store hunting_and_fishing_store bike_store fishing_store")
_k("avm", "department_store discount_store shopping_mall shopping_center outlet_store variety_store dollar_store")
_k("fabrika", "manufacturer industrial_equipment_manufacturer textile_manufacturer industrial_company chemical_plant appliance_manufacturer auto_manufacturer food_manufacturer furniture_manufacturer cosmetic_manufacturer glass_manufacturer paper_mill clothing_manufacturer shoe_factory mattress_manufacturing iron_and_steel_industry steel_fabricator commercial_industrial leather_products_manufacturer toy_manufacturer medical_products_manufacturer brewery distillery bottling_plant food_processing meat_processing flour_mill")
_k("ambalaj", "packaging_contractors_and_service plastics_company plastic_manufacturer packing_supply_store plastic_fabrication_company packaging_supply_store plastic_injection_molding_workshop")
_k("depo", "freight_and_cargo_service storage_facility shipping_center warehouse logistics_company courier_and_delivery_service distribution_center b2b_storage warehouse_rental_service")
_k("matbaa", "printing_service screen_printing_t_shirt_printing commercial_printer sign_making print_shop")
_k("hirdavat", "hardware_store building_supply_store home_improvement_store paint_store tile_store plumbing_supply electrical_supply_store hardware_home_and_garden_store")
_k("tarim", "farm_equipment_and_supply livestock_feed_and_supply_store fertilizer_store agricultural_seed_store agricultural_cooperative")
_k("temizleme", "dry_cleaning laundromat laundry_service carpet_cleaning dry_cleaning_and_laundry")

GIDA = set("market toptan manav pazar kasap balik firin pastane dondurma sarkuteri aktar icecek bufe durum pide kafe restoran kuruyemis".split())
YEMEK = set("durum pide kafe restoran otel".split())
ESNEK = {None, "fabrika", "depo", "tarim", "avm", "mobilya", "hediye", "toptan", "zuccaciye"} | GIDA
R = re.compile
# İşletme değil / poşet kullanmayan yerler ve yanlış kategoriyle gelenler
DISLA = R(r"\b(okul\w*|lise\w*|ilkokul\w*|anaokul\w*|kres\w*|universite\w*|camii?|belediye\w*|mudurlu\w*|kaymakam\w*|muhtar\w*|dernek|dernegi|vakf\w*|sendika\w*|avukat\w*|hukuk|"
          r"emlak\w*|gayrimenkul|sigorta\w*|noter\w*|eczane\w*|hastane\w*|dis (klinik|poliklinik|hekim)\w*|klinik\w*|veteriner\w*|oto yikama|rent ?a ?car|kuafor\w*|berber\w*|guzellik|"
          r"hali saha|spor salonu|fitness|petrol\w*|opet|shell|atm|bankasi|ptt|mezar\w*|otopark|apartman\w*|konut\w*|sitesi|yurdu|dershane\w*|mimarlik|muhendislik|insaat|cati ustasi|"
          r"kaporta|mermer|komur|hurda\w*|piknik|barinagi|haber ajansi|raf sistem\w*|market ekipman\w*|meydani|sokagi|parki|plaji|sahili|kapandi|satilik|kiralik|ilan\w*|fan ?club|taraftar)\b")
ADKURAL = [  # ilk uyan kazanır
    ("ambalaj", R(r"ambalaj|\bposet|naylon torba|\bstrec\b|plastik poset")),
    ("pide", R(r"\bpide|lahmacun|pizza")),
    ("durum", R(r"doner\b|donerci|durum(cu\w*)?\b|kebap|kebab|cig ?kofte|kokorec|tantuni|kofte|burger|\bmidye|kumru\b|cigerci|kumpir")),
    ("kuruyemis", R(r"kuru ?yemis|\bcerez|leblebi")),
    ("sarkuteri", R(r"sarkuteri|\bpeynir|sut urun|mandira\b|\bsutcu(luk)?\b(?! imam)|delikates|zeytinci|yoresel|koy urun")),
    ("aktar", R(r"\baktar(i|lar|iye)?\b|baharat|\battar\b|bitkisel urun|\bbal (evi|dunyasi|urun)")),
    ("hirdavat", R(r"hirdavat|nalbur|rulman|yapi malzeme|civata")),
    ("spor", R(r"balikcilik malzeme|\bolta\b|av malzeme|\bmarine?\b|\btekne\b|\byat\b")),
    ("balik", R(r"balik (pazari|market|hali|satis|evi)|balikci(lik)?\b|su urunleri|balikhane")),
    ("kasap", R(r"\bkasap(lar|cilik)?\b|\bkasabi\b|\bet (market|pazar|urun|galeri|evi|dunyasi|mamul|ve tavuk)|et balik kurumu|\bpilic|tavukcu\b|tavuk (market|pazar|evi)|sakatat")),
    ("pazar", R(r"\b(pazartesi|sali|carsamba|persembe|cuma|cumartesi|semt|halk) pazari\b|\bpazar yeri\b|\bsebze (ve meyve )?hali\b|toptanci hali")),
    ("manav", R(r"\bmanav(i|lar)?\b|sebze|meyve")),
    ("firin", R(r"\bfirin(i|cilik|ci|lar)?\b|\bekmek|unlu ma|\bsimit|\byufka")),
    ("pastane", R(r"pastane|patisserie|\bpasta (evi|&|ve)|\btatli(ci|lari|cilik|si)?\b|baklava|borek|kurabiye|waffle|cikolata|\blokum|sekerleme|kunefe|\bhelva")),
    ("dondurma", R(r"dondurma")),
    ("toptan", R(r"toptan|gida (paz|dag|san|tic|ltd)\w*|\bdagitim\b|cash ?(&|and|ve)? ?carry")),
    ("icecek", R(r"\bsu (bayi\w*|istasyon\w*|satis|dagitim)|damacana|mesrubat|\bicecek")),
    ("bufe", R(r"\bbufe(si)?\b|\btekel\b|\btutun")),
    ("market", R(r"super ?market|hiper ?market|\bgross?\b|\bbakkal|\bbim\b|\ba ?101\b|\bsok( market| mini)?\b|migros|carrefour|\bmarket(i|ler|leri|cilik)?\b|mini ?market|\bgida\b|kooperatif market|tarim kredi .*market")),
    ("tarim", R(r"tarim kredi|zirai|\byem(ci| bayi)|tohum|gubre")),
]
MARKET_DEGIL = R(r"pet ?market|yapi ?market|oto ?market|elektro|telefon|cep ?market|kozmetik|parfum|\bspor\b|mobil|perde|\bhali\b|zuccaciye|giyim|tekstil|butik|kirtasiye|oyuncak|hirdavat|nalbur|teknik|bilgisayar|ayakkabi|marketing|dijital|digital|reklam|\byapi\b|zirai|boya|avize|beyaz esya|akvaryum|cicek|bebe|jeep|off ?road|4x4|\blastik|\boto\b|motor|yedek parca|medikal|medical|\bhobi\b|\bahsap\b|\bav\b|kamera|camera|plastik|elektrik|\bpet\b|petrol|\btarim(?! kredi)|gubre|\byem\b|\bfide|\bsera\b|bahce malzeme|insaat|makin|solar|enerji|tup\b|ticaret merkezi|\bavm\b")
YEMEK_AD = R(r"restoran|restaurant|restorant|lokanta|steak|sofra|izgara|mangal|\bcafe|\bkafe|kahve|kahvalti|ocakbasi|meyhane|bistro|coffee|lounge|\bbar\b|pub\b")
SON_AD = [
    ("restoran", R(r"restoran|restaurant|restorant|lokanta|ocakbasi|sofrasi|izgara")), ("kafe", R(r"\bcafe\b|\bkafe\b|coffee|kahve|kiraathane|cay (evi|bahce)")),
    ("giyim", R(r"\bbutik\b|giyim|tekstil|\bmoda\b|triko|konfeksiyon")), ("kirtasiye", R(r"kirtasiye|kitabevi")), ("kozmetik", R(r"kozmetik|parfum")),
    ("kuyumcu", R(r"kuyumcu|sarraf|mucevher")), ("cicek", R(r"cicek(ci|cilik)|fidan")), ("zuccaciye", R(r"zuccaciye")), ("ayakkabi", R(r"ayakkabi")),
    ("hirdavat", R(r"hirdavat|nalbur")), ("temizleme", R(r"kuru temizleme|camasirhane|hali yikama")), ("matbaa", R(r"matbaa|\breklam")),
    ("depo", R(r"lojistik|nakliyat|\bkargo")), ("fabrika", R(r"fabrika|imalat|uretim tesis")),
]


def sektor(kat, hiy, ad):
    """Kategori + ad -> programın sektör anahtarı; bizi ilgilendirmiyorsa None."""
    n = duz(ad)
    if DISLA.search(n):
        return None
    k = KAT.get(kat)
    if k is None and hiy:
        for h in reversed(hiy):
            if h in KAT:
                k = KAT[h]
                break
    ada = None
    for s, rx in ADKURAL:
        if rx.search(n) and not (s == "market" and MARKET_DEGIL.search(n)):
            ada = s
            break
    if ada:
        if ada == "ambalaj":
            return "ambalaj" if k in (None, "fabrika", "toptan", "matbaa", "ambalaj", "depo", "market") else k
        if k in YEMEK and ada not in YEMEK and YEMEK_AD.search(n):
            return k                      # "Balıkçı Nevzat Restoran", "Fırın Cafe" → yeme-içme yeri
        return ada if k in ESNEK else k   # giyim/elektronik… gibi kesin kategoriler adın önünde
    if k == "market" and MARKET_DEGIL.search(n):
        k = None                          # "Offroad Jeep Market", "Tarım Market": gıda marketi değil
    if k:
        return k
    for s, rx in SON_AD:
        if rx.search(n):
            return s
    return None


# ---------------------------------------------------------------- alanlar
IL = {1: "Adana", 2: "Adıyaman", 3: "Afyonkarahisar", 4: "Ağrı", 5: "Amasya", 6: "Ankara", 7: "Antalya", 8: "Artvin", 9: "Aydın", 10: "Balıkesir", 11: "Bilecik", 12: "Bingöl", 13: "Bitlis", 14: "Bolu", 15: "Burdur", 16: "Bursa", 17: "Çanakkale", 18: "Çankırı", 19: "Çorum", 20: "Denizli", 21: "Diyarbakır", 22: "Edirne", 23: "Elazığ", 24: "Erzincan", 25: "Erzurum", 26: "Eskişehir", 27: "Gaziantep", 28: "Giresun", 29: "Gümüşhane", 30: "Hakkari", 31: "Hatay", 32: "Isparta", 33: "Mersin", 34: "İstanbul", 35: "İzmir", 36: "Kars", 37: "Kastamonu", 38: "Kayseri", 39: "Kırklareli", 40: "Kırşehir", 41: "Kocaeli", 42: "Konya", 43: "Kütahya", 44: "Malatya", 45: "Manisa", 46: "Kahramanmaraş", 47: "Mardin", 48: "Muğla", 49: "Muş", 50: "Nevşehir", 51: "Niğde", 52: "Ordu", 53: "Rize", 54: "Sakarya", 55: "Samsun", 56: "Siirt", 57: "Sinop", 58: "Sivas", 59: "Tekirdağ", 60: "Tokat", 61: "Trabzon", 62: "Tunceli", 63: "Şanlıurfa", 64: "Uşak", 65: "Van", 66: "Yozgat", 67: "Zonguldak", 68: "Aksaray", 69: "Bayburt", 70: "Karaman", 71: "Kırıkkale", 72: "Batman", 73: "Şırnak", 74: "Bartın", 75: "Ardahan", 76: "Iğdır", 77: "Yalova", 78: "Karabük", 79: "Kilis", 80: "Osmaniye", 81: "Düzce"}
IL_DUZ = {duz(v): v for v in IL.values()}


def telefon(l):
    """Cep numarası varsa o (WhatsApp için), yoksa sabit hat. Okunur biçim: 0538 245 09 30"""
    cep = sabit = ""
    for p in l or []:
        d = re.sub(r"\D", "", p or "")
        if d.startswith("0090"):
            d = d[4:]
        elif d.startswith("90") and len(d) >= 9:
            d = d[2:]
        elif d.startswith("0"):
            d = d[1:]
        if len(d) == 10 and d[0] == "5" and not cep:
            cep = f"0{d[:3]} {d[3:6]} {d[6:8]} {d[8:]}"
        elif len(d) == 10 and d[0] in "234" and not d.startswith("444") and not sabit:
            sabit = f"0{d[:3]} {d[3:6]} {d[6:8]} {d[8:]}"
        elif len(d) == 10 and d.startswith("850") and not sabit:
            sabit = f"0850 {d[3:6]} {d[6:8]} {d[8:]}"
        elif len(d) == 7 and d.startswith("444") and not sabit:
            sabit = f"444 {d[3:5]} {d[5:]}"
    return cep or sabit


def web(l):
    for u in l or []:
        u = (u or "").strip()
        if u and not re.search(r"facebook\.|instagram\.|twitter\.|//x\.com|wa\.me|linktr|goo\.gl|maps\.", u):
            return re.sub(r"/+$", "", re.sub(r"[?#].*$", "", u))[:120]
    return ""


def eposta(l):
    for e in l or []:
        e = (e or "").strip().lower()
        if re.fullmatch(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}", e) and not re.search(r"\.(png|jpg)$|example\.|sentry|wixpress", e):
            return e
    return ""


def sosyal(l, w):
    f = ""
    for u in (l or []) + (w or []):
        m = re.search(r"instagram\.com/([A-Za-z0-9._]{2,40})", u or "")
        if m and m.group(1).lower() not in ("p", "explore", "reel", "stories"):
            return "i:" + m.group(1)
        m = re.search(r"facebook\.com/(?:profile\.php\?id=)?([A-Za-z0-9.\-_%]{3,80})", u or "")
        if m and not f:
            f = "f:" + m.group(1)
    return f


def ad_temiz(ad, marka):
    ad = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200d]", "", ad or "")
    ad = re.sub(r"\s*\(?\+?9?0?\s?5\d{2}[\s\d]{7,12}\)?", " ", ad)      # ada yazılmış telefon
    ad = re.sub(r"\s+", " ", ad).strip(" -–|•*.,")
    ad = " ".join(w[:1] + w[1:].replace("I", "ı").replace("İ", "i").lower() if re.search(r"[a-zçğıöşü][ÇĞİIÖŞÜ]|^(?=.*[ÇĞİÖŞÜ])[A-ZÇĞİÖŞÜ]{2,}[a-zçğıöşü]{2,}", w) else w for w in ad.split(" "))  # "KuruyemİŞ" → "Kuruyemiş"
    if marka and duz(marka) not in duz(ad):
        ad = re.sub(r"\s+(İstanbul|Tekirdağ)$", "", ad)
        ad = f"{marka} {ad}"                                          # "Merkez Silivri" → "A101 Merkez Silivri"
    return ad[:90]


def adres(a, ad):
    s = re.sub(r"\s+", " ", (a or {}).get("freeform") or "").strip(" ,")
    if ad and duz(s).startswith(duz(ad)):
        s = s[len(ad):].strip(" ,-")
    s = re.sub(r"\b(N:?[\w/\-.,]+)(\1)+", r"\1", s)                    # "N:35N:35N:35"
    return s[:110]


def mesafe_km(a, b, c, d):
    x = math.radians(c - a)
    y = math.radians(d - b) * math.cos(math.radians((a + c) / 2))
    return 6371 * math.hypot(x, y)


def ilceler(rows):
    """Aynı ilçenin farklı yazılışlarını birleştir, boş olanı komşudan tamamla. rows: [(satır, ilçe_ham, il)]"""
    yaz = collections.defaultdict(collections.Counter)
    for _, h, _ in rows:
        h = (h or "").strip()
        if h and len(h) < 40:
            yaz[re.sub(r"[^a-z]", "", duz(h))][h] += 1
    dog = {}
    for k, c in yaz.items():
        en = sorted(c.items(), key=lambda t: (-(t[1] * (1 if t[0] != t[0].upper() and t[0] != t[0].lower() else 0.01)), t[0]))[0][0]
        dog[k] = en if en != en.upper() else " ".join(w[:1] + w[1:].replace("I", "ı").replace("İ", "i").lower() for w in en.split())
    cok = {k for k, c in yaz.items() if sum(c.values()) >= 30}          # yeterince geçen ilçe adları (tek seferlik yazılar elenir)
    kare = collections.defaultdict(collections.Counter)
    gec = []
    for r, h, il in rows:
        k = re.sub(r"[^a-z]", "", duz(h))
        ilce = dog.get(k, "") if k in cok and k not in IL_DUZ else ""
        if not il and k in IL_DUZ:
            il = IL_DUZ[k]
        gec.append([r, ilce, il])
        if ilce or il:
            kare[(math.floor(r[2] * 50), math.floor(r[3] * 50))][(ilce, il)] += 1
    for g in gec:
        r, ilce, il = g
        if not ilce or not il:
            a, b = math.floor(r[2] * 50), math.floor(r[3] * 50)
            t = collections.Counter()
            for i in (a - 1, a, a + 1):
                for j in (b - 1, b, b + 1):
                    for (x, y), n in kare.get((i, j), {}).items():
                        if x and y and (not ilce or x == ilce) and (not il or y == il):
                            t[(x, y)] += n * (3 if (i, j) == (a, b) else 1)
            if t:
                (x, y), _ = t.most_common(1)[0]
                ilce, il = ilce or x, il or y
        r[7] = " / ".join(x for x in (ilce, il) if x)


def daha_iyi(a, b):
    """Aynı işletmenin iki kaydı: dolu alanları birleştir (a kalır)."""
    for i in (4, 5, 6, 7, 9, 10):
        if not a[i] and b[i]:
            a[i] = b[i]
    if b[4].startswith("05") and not a[4].startswith("05"):
        a[4] = b[4]
    a[11] = max(a[11], b[11])
    if a[1] != b[1] and b[1] in GIDA and a[1] not in GIDA:
        a[1] = b[1]
    return a


def tekille(rows):
    """Aynı ad + 300 m ya da aynı telefon + 500 m + benzer ad = tek kayıt. (0,005° karelerle aranır: zincirlerde yavaşlamasın)"""
    rows.sort(key=lambda r: (-(bool(r[4]) + bool(r[9]) + bool(r[5])), -r[11]))
    ad_iz, tel_iz, ayni, cik = collections.defaultdict(list), collections.defaultdict(list), {}, []   # ayni: (ad, adres) ve (ad, telefon) → 5 km içinde tek kayıt
    for r in rows:
        k = anahtar(r[0])
        a, b = math.floor(r[2] * 200), math.floor(r[3] * 200)
        komsu = [(i, j) for i in (a - 1, a, a + 1) for j in (b - 1, b, b + 1)]
        es = next((o for i, j in komsu for o in ad_iz.get((k, i, j), ()) if mesafe_km(o[2], o[3], r[2], r[3]) < .3), None)
        if not es and r[4]:
            t = set(re.split(r"[^a-z0-9]+", duz(r[0]))) - GENEL
            for i, j in komsu:
                for o in tel_iz.get((r[4], i, j), ()):
                    u = set(re.split(r"[^a-z0-9]+", duz(o[0]))) - GENEL
                    if len(t & u) >= max(1, min(len(t), len(u)) * .5) and mesafe_km(o[2], o[3], r[2], r[3]) < .5:
                        es = o
                        break
                if es:
                    break
        ek = [q for q in ((k, "a" + duz(r[6])) if len(r[6]) > 9 else None, (k, r[4]) if r[4] else None) if q and len(k) > 5]
        if not es:
            es = next((ayni[q] for q in ek if q in ayni and mesafe_km(ayni[q][2], ayni[q][3], r[2], r[3]) < 5), None)
        if es:
            daha_iyi(es, r)
            continue
        for q in ek:
            ayni.setdefault(q, r)
        cik.append(r)
        ad_iz[(k, a, b)].append(r)
        if r[4]:
            tel_iz[(r[4], a, b)].append(r)
    return cik


def cevir(kayitlar):
    """Overture sözlükleri → program satırları (süzülmüş, tekilleştirilmiş)."""
    ham, say = [], collections.Counter()
    for x in kayitlar:
        say["okunan"] += 1
        if x["durum"] == "permanently_closed" or (x["guven"] or 0) < GUVEN_ALT or not (x["ad"] or "").strip():
            say["kapalı/zayıf"] += 1
            continue
        s = sektor(x["kat"], x["hiy"], (x["marka"] + " " if x["marka"] else "") + x["ad"])
        if not s:
            say["sektör dışı"] += 1
            continue
        ad = ad_temiz(x["ad"], x["marka"])
        if len(re.sub(r"\W", "", ad)) < 2:
            continue
        a = x["adr"] or {}
        pk = re.match(r"\s*(\d{2})\d{3}\b", str(a.get("postcode") or ""))
        rg = re.match(r"(?:TR-)?(\d{2})$", str(a.get("region") or "").strip())
        il = IL.get(int(pk.group(1))) if pk else IL.get(int(rg.group(1))) if rg else IL_DUZ.get(re.sub(r"[^a-z]", "", duz(a.get("region") or "")))
        r = [ad, s, round(x["lat"], 5), round(x["lon"], 5), telefon(x["phones"]), web(x["websites"]), adres(a, ad), "",
             "v" + re.sub(r"[^0-9a-f]", "", x["id"].lower())[:11], eposta(x["emails"]), sosyal(x["socials"], x["websites"]), round(100 * (x["guven"] or 0))]
        ham.append((r, a.get("locality"), il or ""))
    ilceler(ham)
    # adresi başka ilçeyle biten kayıt (yanlış yere konmuş) alınmaz: "… No:3 Küçükçekmece" ama konumu Silivri
    ad_ilce = collections.Counter(tuple(r[7].split(" / ")) for r, _, _ in ham if " / " in r[7])
    bilinen = collections.defaultdict(set)
    for (ic, i), n in ad_ilce.items():
        k = re.sub(r"[^a-z]", "", duz(ic))
        if n >= 30 and len(k) > 4 and k != "merkez":
            bilinen[i].add(k)
    rows = []
    for r, _, _ in ham:
        ic, _, i = r[7].partition(" / ")
        son = re.sub(r"[^a-z]", "", re.sub(r"\b(tr|turkiye|turkey|istanbul|" + re.escape(duz(i) or "istanbul") + r")\b|\d+", " ", duz(r[6])).strip().split(" ")[-1]) if r[6] and i else ""
        if son and son in bilinen[i] and son != re.sub(r"[^a-z]", "", duz(ic)) and not re.search(r"(cad|cd|sok|sk|yolu|bulvari|blv|mah)\w*$", duz(r[6]).strip()):
            say["yanlış yerde"] += 1
            continue
        rows.append(r)
    once = len(rows)
    rows = tekille(rows)
    say["alınan"], say["mükerrer"] = len(rows), once - len(rows)
    say["telefonlu"] = sum(1 for r in rows if r[4])
    say["cep"] = sum(1 for r in rows if r[4].startswith("05"))
    say["e-postalı"] = sum(1 for r in rows if r[9])
    return rows, say


# ---------------------------------------------------------------- indirme (DuckDB, S3 herkese açık)
def al(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "mag-veri-derleyici/2.1 (github.com/xfranerx53)"}), timeout=60).read().decode("utf-8", "replace")


def son_surum():
    for dene in range(4):
        try:
            v = json.loads(al("https://stac.overturemaps.org/catalog.json")).get("latest")
            if v:
                return v
        except Exception as e:
            log("sürüm (stac):", e)
        try:
            x = al("https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/?list-type=2&prefix=release/&delimiter=/")
            return sorted(re.findall(r"<Prefix>release/([0-9][^/<]+)/</Prefix>", x))[-1]
        except Exception as e:
            log("sürüm (liste):", e)
        time.sleep(20 * (dene + 1))
    raise SystemExit("Overture sürümü bulunamadı")


def indir(rel):
    import duckdb
    P = f"s3://overturemaps-us-west-2/release/{rel}/theme=places/type=place/*"
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2'; SET memory_limit='6GB'; SET http_retries=8;")
    sutun = {r[0] for r in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{P}', hive_partitioning=1) LIMIT 1").fetchall()}
    eksik = {"taxonomy", "names", "phones", "addresses", "bbox", "confidence"} - sutun
    if eksik:
        raise SystemExit("Overture şeması değişmiş, eksik sütun: " + ", ".join(sorted(eksik)))
    durum = "operating_status" if "operating_status" in sutun else "NULL"
    cur = con.execute(f"""SELECT id, names.primary, taxonomy.primary, taxonomy.hierarchy, confidence, {durum}, phones, emails, websites, socials,
        addresses[1].freeform, addresses[1].locality, addresses[1].postcode, addresses[1].region, brand.names.primary,
        (bbox.ymin+bbox.ymax)/2, (bbox.xmin+bbox.xmax)/2
      FROM read_parquet('{P}', hive_partitioning=1)
      WHERE bbox.xmin BETWEEN 25.6 AND 44.9 AND bbox.ymin BETWEEN 35.7 AND 42.2 AND addresses[1].country='TR'""")
    while True:
        l = cur.fetchmany(20000)
        if not l:
            return
        for t in l:
            yield dict(id=t[0], ad=t[1], kat=t[2], hiy=t[3], guven=t[4], durum=t[5], phones=t[6], emails=t[7], websites=t[8], socials=t[9],
                       adr=dict(freeform=t[10], locality=t[11], postcode=t[12], region=t[13]), marka=t[14], lat=t[15], lon=t[16])


def yaz(rows, rel):
    hedef = os.path.join(PARCA, KOD)
    shutil.rmtree(hedef, ignore_errors=True)
    os.makedirs(hedef)
    blok = collections.defaultdict(list)
    for r in rows:
        blok[f"{math.floor(r[2] * 10) // BLOK}_{math.floor(r[3] * 10) // BLOK}"].append(r)
    for k, l in blok.items():
        with gzip.open(os.path.join(hedef, k + ".jsonl.gz"), "wt", encoding="utf-8") as f:
            for r in l:
                f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    with open(os.path.join(hedef, "_ozet.json"), "w", encoding="utf-8") as f:
        json.dump({"kod": KOD, "ad": AD, "adet": len(rows), "yer": 0, "tarih": datetime.date.today().isoformat(), "surum": rel,
                   "tel": sum(1 for r in rows if r[4]), "ep": sum(1 for r in rows if r[9])}, f, ensure_ascii=False)


if __name__ == "__main__":
    t0 = time.time()
    rel = son_surum()
    log("Overture sürümü:", rel)
    rows, say = cevir(indir(rel))
    log("Sayılar:", dict(say))
    if len(rows) < 200000:
        raise SystemExit(f"Beklenenden az kayıt ({len(rows)}), yayına verilmedi.")
    yaz(rows, rel)
    log("bitti:", len(rows), "işletme,", round(time.time() - t0), "sn")
