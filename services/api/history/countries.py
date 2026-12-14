"""Countries: names for the codes the source directory uses, and the countries a place names.

Places in family trees are written every way ("Newbury, Berks", "Tula Governorate, Russian
Empire", "Opheusden, Gelderland, Nederland"), so `countries_in` reads each comma part and
known words. Historic states give every country that holds their records today. It never
guesses from a town name alone: a place with no country, county or region in it gives
nothing, and callers say so.
"""

from __future__ import annotations

import re
import unicodedata

WORLDWIDE = "*"

NAMES: dict[str, str] = {
    "AM": "Armenia", "AR": "Argentina", "AT": "Austria", "AU": "Australia",
    "AZ": "Azerbaijan", "BE": "Belgium", "BG": "Bulgaria", "BO": "Bolivia", "BR": "Brazil",
    "BY": "Belarus", "CA": "Canada", "CH": "Switzerland", "CL": "Chile", "CO": "Colombia",
    "CR": "Costa Rica", "CU": "Cuba", "CY": "Cyprus", "CZ": "Czechia", "DE": "Germany",
    "DK": "Denmark",
    "EC": "Ecuador", "EE": "Estonia", "ES": "Spain", "FI": "Finland", "FR": "France",
    "GB": "United Kingdom", "GE": "Georgia", "GG": "Guernsey", "GR": "Greece", "GT": "Guatemala",
    "HR": "Croatia", "HU": "Hungary", "IE": "Ireland", "IL": "Israel", "IM": "Isle of Man",
    "IN": "India", "IS": "Iceland", "IT": "Italy", "JE": "Jersey", "KG": "Kyrgyzstan",
    "KZ": "Kazakhstan", "LT": "Lithuania", "LU": "Luxembourg", "LV": "Latvia",
    "MD": "Moldova", "MT": "Malta", "MX": "Mexico", "NL": "Netherlands", "NO": "Norway",
    "NZ": "New Zealand", "PE": "Peru", "PL": "Poland", "PT": "Portugal", "PY": "Paraguay",
    "RO": "Romania", "RS": "Serbia", "RU": "Russia", "SE": "Sweden", "SI": "Slovenia",
    "SK": "Slovakia", "TJ": "Tajikistan", "TM": "Turkmenistan", "TR": "Türkiye", "UA": "Ukraine",
    "US": "United States", "UY": "Uruguay", "UZ": "Uzbekistan", "VE": "Venezuela",
    "ZA": "South Africa",
}  # fmt: skip

_UK_COUNTIES = """
bedfordshire beds berkshire berks buckinghamshire bucks cambridgeshire cambs cheshire
cornwall cumberland cumbria derbyshire devon devonshire dorset durham essex gloucestershire
gloucs hampshire hants herefordshire hertfordshire herts huntingdonshire kent lancashire
lancs leicestershire lincolnshire lincs london middlesex norfolk northamptonshire
northumberland nottinghamshire notts oxfordshire oxon rutland shropshire salop somerset
staffordshire staffs suffolk surrey sussex warwickshire westmorland wiltshire wilts
worcestershire yorkshire anglesey brecknockshire breconshire caernarfonshire
carnarvonshire cardiganshire carmarthenshire denbighshire flintshire glamorgan
merionethshire monmouthshire montgomeryshire pembrokeshire radnorshire aberdeenshire
argyll ayrshire banffshire berwickshire caithness dumfriesshire fife inverness-shire
kincardineshire lanarkshire midlothian morayshire orkney peeblesshire perthshire
renfrewshire ross-shire roxburghshire selkirkshire shetland stirlingshire sutherland
wigtownshire
"""
# Counties now in Northern Ireland: before 1922 their records sit with Irish ones too.
_NI_COUNTIES = "antrim armagh down fermanagh londonderry tyrone"
_IE_COUNTIES = """
carlow cavan clare cork donegal dublin galway kerry kildare kilkenny laois leitrim
limerick longford louth mayo meath monaghan offaly roscommon sligo tipperary waterford
westmeath wexford wicklow
"""
_US_STATES = [
    "alabama",
    "alaska",
    "arizona",
    "arkansas",
    "california",
    "colorado",
    "connecticut",
    "delaware",
    "florida",
    "hawaii",
    "idaho",
    "illinois",
    "indiana",
    "iowa",
    "kansas",
    "kentucky",
    "louisiana",
    "maine",
    "maryland",
    "massachusetts",
    "michigan",
    "minnesota",
    "mississippi",
    "missouri",
    "montana",
    "nebraska",
    "nevada",
    "new hampshire",
    "new jersey",
    "new mexico",
    "new york",
    "north carolina",
    "north dakota",
    "ohio",
    "oklahoma",
    "oregon",
    "pennsylvania",
    "rhode island",
    "south carolina",
    "south dakota",
    "tennessee",
    "texas",
    "utah",
    "vermont",
    "virginia",
    "washington",
    "west virginia",
    "wisconsin",
    "wyoming",
]
_CA_PROVINCES = [
    "ontario",
    "quebec",
    "québec",
    "manitoba",
    "saskatchewan",
    "alberta",
    "nova scotia",
    "new brunswick",
    "newfoundland",
    "prince edward island",
    "british columbia",
]
_AU_STATES = [
    "new south wales",
    "victoria",
    "queensland",
    "tasmania",
    "south australia",
    "western australia",
    "northern territory",
    "van diemen's land",
]

# Words in a place that name a country or a region of one. Historic states list every
# country that holds their records now.
_ALIASES: dict[str, list[str]] = {
    "uk": ["GB"], "u.k.": ["GB"], "great britain": ["GB"], "britain": ["GB"],
    "england": ["GB"], "scotland": ["GB"], "wales": ["GB"], "cymru": ["GB"],
    "northern ireland": ["GB", "IE"], "ireland": ["IE", "GB"], "eire": ["IE"],
    "éire": ["IE"], "irish free state": ["IE"], "republic of ireland": ["IE"],
    "isle of man": ["IM", "GB"], "jersey": ["JE", "GB"], "guernsey": ["GG", "GB"],
    "alderney": ["GG", "GB"], "sark": ["GG", "GB"], "channel islands": ["JE", "GG", "GB"],
    "usa": ["US"], "u.s.a.": ["US"], "us": ["US"], "united states of america": ["US"],
    "america": ["US"],
    "nederland": ["NL"], "holland": ["NL"], "the netherlands": ["NL"],
    "belgië": ["BE"], "belgique": ["BE"], "deutschland": ["DE"], "prussia": ["DE", "PL", "RU"],
    "preussen": ["DE", "PL", "RU"], "east prussia": ["DE", "PL", "RU", "LT"],
    "bavaria": ["DE"], "bayern": ["DE"], "saxony": ["DE"], "silesia": ["PL", "DE", "CZ"],
    "pomerania": ["PL", "DE"], "posen": ["PL", "DE"], "west prussia": ["PL", "DE"],
    "österreich": ["AT"], "osterreich": ["AT"], "austria-hungary": ["AT", "HU", "CZ", "SK",
    "PL", "UA", "RO", "HR", "SI", "RS", "IT"], "austro-hungarian empire": ["AT", "HU", "CZ",
    "SK", "PL", "UA", "RO", "HR", "SI", "RS", "IT"], "bohemia": ["CZ"], "moravia": ["CZ"],
    "czech republic": ["CZ"], "czechoslovakia": ["CZ", "SK"], "galicia": ["PL", "UA"],
    "galizien": ["PL", "UA"], "bukovina": ["UA", "RO"], "bukowina": ["UA", "RO"],
    "polska": ["PL"], "congress poland": ["PL"], "kingdom of poland": ["PL"],
    "russian empire": ["RU", "UA", "BY", "PL", "LT", "LV", "EE", "MD", "FI", "GE", "AM", "AZ"],
    "russia": ["RU"], "rossiya": ["RU"], "россия": ["RU"], "ussr": ["RU", "UA", "BY", "MD",
    "LT", "LV", "EE", "GE", "AM", "AZ", "KZ", "KG", "TJ", "TM", "UZ"], "soviet union": ["RU",
    "UA", "BY", "MD", "LT", "LV", "EE", "GE", "AM", "AZ", "KZ", "KG", "TJ", "TM", "UZ"],
    "україна": ["UA"], "ukrainian ssr": ["UA"], "belorussia": ["BY"], "byelorussia": ["BY"],
    "bessarabia": ["MD", "UA", "RO"], "moldavia": ["MD", "RO"], "volhynia": ["UA"],
    "podolia": ["UA"], "livonia": ["LV", "EE"], "courland": ["LV"], "estland": ["EE"],
    "lietuva": ["LT"], "latvija": ["LV"], "eesti": ["EE"], "suomi": ["FI"],
    "sverige": ["SE"], "norge": ["NO"], "danmark": ["DK"], "españa": ["ES"],
    "italia": ["IT"], "brasil": ["BR"], "méxico": ["MX"], "magyarország": ["HU"],
    "hungary": ["HU"], "yugoslavia": ["RS", "HR", "SI"], "romania": ["RO"], "românia": ["RO"],
    "ottoman empire": [], "holy land": [], "palestine": ["IL"],
}  # fmt: skip


def _region_table() -> dict[str, list[str]]:
    table: dict[str, list[str]] = {}
    for word in _UK_COUNTIES.split():
        table[word] = ["GB"]
    for word in _IE_COUNTIES.split():
        table[word] = ["IE"]
        for prefix in ("county ", "co. ", "co "):
            table[prefix + word] = ["IE"]
    for word in _NI_COUNTIES.split():
        table[word] = ["GB", "IE"]
        for prefix in ("county ", "co. ", "co "):
            table[prefix + word] = ["GB", "IE"]
    for names, code in ((_US_STATES, "US"), (_CA_PROVINCES, "CA"), (_AU_STATES, "AU")):
        for name in names:
            table[name] = [code]
    for code, name in NAMES.items():
        table[name.lower()] = [code]
    table.update(_ALIASES)
    table["georgia"] = ["GE", "US"]  # the country or the state: both are possible
    return table


_TABLE = _region_table()
# Words too common to count unless they are a whole comma part ("Down", not "Down Lane").
_WHOLE_PART_ONLY = {
    "down",
    "us",
    "georgia",
    "jersey",
    "victoria",
    "washington",
    "america",
    "clare",
    "cork",
    "kent",
    "durham",
    "london",
    "ohio",
    "maine",
    "sark",
    "meath",
}


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFC", text).lower().strip()
    return re.sub(r"\s+", " ", text)


def countries_in(place: str) -> list[str]:
    """The country codes a place's own words name. The last part usually names the country;
    each part before it can narrow that down.

    "Newbury, Berkshire, England" → ["GB"]; "Tula, Russian Empire" → RU, UA, BY…;
    "Newbury" → [] (a town alone isn't enough to say which country).
    """
    found: list[str] = []
    parts = [_plain(p) for p in re.split(r"[,;/]", place or "") if p.strip()]
    for part in reversed(parts):  # the country is usually last
        codes = _TABLE.get(part)
        if codes is None and part not in _WHOLE_PART_ONLY:
            words = re.findall(r"[\w'.-]+", part)
            for n in (3, 2, 1):
                for i in range(len(words) - n + 1):
                    phrase = " ".join(words[i : i + n])
                    if phrase in _WHOLE_PART_ONLY:
                        continue
                    if phrase in _TABLE:
                        codes = _TABLE[phrase]
                        break
                if codes is not None:
                    break
        if not codes:
            continue
        if not found:
            found = list(dict.fromkeys(codes))
        else:
            # A more specific part narrows what the outer parts allowed: "Georgia, USA"
            # is the state, "Galicia, Austria-Hungary" is Poland or Ukraine today.
            narrower = [c for c in found if c in codes]
            found = narrower or found
    return found


def name_of(code: str) -> str:
    return "Worldwide" if code == WORLDWIDE else NAMES.get(code, code)


def describe(codes: list[str]) -> str:
    return ", ".join(name_of(c) for c in codes)
