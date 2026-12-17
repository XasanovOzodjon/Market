import math
from apps.shops.models import Region

# O'zbekistonning 14 ta hududi markaz koordinatalari va nom variantlari
REGION_GEO = [
    {
        "code": "toshkent-shahri",
        "lat": 41.2995,
        "lon": 69.2401,
        "aliases": ("tashkent city", "toshkent shahri", "tashkent", "toshkent", "ташкент"),
    },
    {
        "code": "toshkent-viloyati",
        "lat": 41.0500,
        "lon": 69.3500,
        "aliases": ("tashkent region", "toshkent viloyati", "tashkent province", "nurafshon", "chirchik", "chirchiq", "olmaliq", "angren", "ташкентская область"),
    },
    {
        "code": "samarqand",
        "lat": 39.6542,
        "lon": 66.9597,
        "aliases": ("samarkand", "samarqand", "самарканд"),
    },
    {
        "code": "buxoro",
        "lat": 39.7747,
        "lon": 64.4286,
        "aliases": ("bukhara", "buxoro", "бухара"),
    },
    {
        "code": "andijon",
        "lat": 40.7821,
        "lon": 72.3442,
        "aliases": ("andijan", "andijon", "андижан"),
    },
    {
        "code": "fargona",
        "lat": 40.3842,
        "lon": 71.7843,
        "aliases": ("fergana", "fargona", "farg'ona", "ferghana", "qo'qon", "kokand", "margilan", "фергана"),
    },
    {
        "code": "namangan",
        "lat": 40.9983,
        "lon": 71.6726,
        "aliases": ("namangan", "наманган"),
    },
    {
        "code": "qashqadaryo",
        "lat": 38.8606,
        "lon": 65.7891,
        "aliases": ("kashkadarya", "qashqadaryo", "qarshi", "karshi", "shahrisabz", "кашкадарья", "карши"),
    },
    {
        "code": "surxondaryo",
        "lat": 37.2242,
        "lon": 67.2783,
        "aliases": ("surkhandarya", "surxondaryo", "termez", "termiz", "сурхандарья", "термез"),
    },
    {
        "code": "xorazm",
        "lat": 41.5500,
        "lon": 60.6333,
        "aliases": ("khorezm", "xorazm", "urgench", "urganch", "xiva", "khiva", "хорезм", "ургенч"),
    },
    {
        "code": "navoiy",
        "lat": 40.0844,
        "lon": 65.3792,
        "aliases": ("navoi", "navoiy", "zarafshan", "навои"),
    },
    {
        "code": "jizzax",
        "lat": 40.1158,
        "lon": 67.8422,
        "aliases": ("jizzakh", "jizzax", "джизак"),
    },
    {
        "code": "sirdaryo",
        "lat": 40.4897,
        "lon": 68.7842,
        "aliases": ("syrdarya", "sirdaryo", "gulistan", "guliston", "сырдарья", "гулистан"),
    },
    {
        "code": "qoraqalpogiston",
        "lat": 42.4531,
        "lon": 59.6103,
        "aliases": ("karakalpakstan", "qoraqalpogiston", "qoraqalpog'iston", "nukus", "нукус", "каракалпакстан"),
    },
]


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def match_region(lat=None, lon=None, region_name: str = "", city: str = "") -> Region | None:
    """Koordinata yoki shahar/viloyat nomidan bazadagi Region ni topadi."""
    text = f"{region_name or ''} {city or ''}".strip().lower()
    if text:
        # Toshkent viloyati va shahrini aniq ajratish
        if any(a in text for a in REGION_GEO[1]["aliases"]):
            reg = Region.objects.filter(code="toshkent-viloyati").first()
            if reg:
                return reg
        for entry in REGION_GEO:
            if any(alias in text for alias in entry["aliases"]):
                reg = Region.objects.filter(code=entry["code"]).first()
                if reg:
                    return reg

    if lat is not None and lon is not None:
        try:
            lat_f = float(lat)
            lon_f = float(lon)
        except (TypeError, ValueError):
            return None

        # O'zbekiston geografik chegarasi (taxminiy)
        if 37.0 <= lat_f <= 45.7 and 55.8 <= lon_f <= 73.3:
            best_code = None
            best_dist = float("inf")
            for entry in REGION_GEO:
                dist = _haversine_km(lat_f, lon_f, entry["lat"], entry["lon"])
                if dist < best_dist:
                    best_dist = dist
                    best_code = entry["code"]
            if best_code:
                return Region.objects.filter(code=best_code).first()

    return None
