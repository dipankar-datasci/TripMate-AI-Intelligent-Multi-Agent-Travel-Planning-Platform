"""Flight-status search for TripMate AI.

Location resolution uses ISO country data, curated aliases and the local
airportsdata IATA database. No extra API calls are needed to resolve locations.
AviationStack supplies flight status, not fares, booking or guaranteed routes.
"""

import os
import re
import unicodedata
from collections import defaultdict
from typing import Optional

import airportsdata
import certifi
import pycountry
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = (os.getenv("AVIATIONSTACK_API_KEY") or "").strip()
# Default is configurable; Kolkata is the fallback for this project.
DEFAULT_ORIGIN_IATA = os.getenv("DEFAULT_ORIGIN_IATA", "CCU").strip().upper()
BASE_URL = "https://api.aviationstack.com/v1/flights"
AIRPORTS = airportsdata.load("IATA")


# ---------------------------------------------------------------------------
# Country names, alternate spellings and aliases
# ---------------------------------------------------------------------------

def normalize_location(text: str) -> str:
    """Case-fold text, remove accents and normalize punctuation/abbreviations."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    # U.S.A., U.K., U.A.E., etc.; preserve the separation in other words.
    text = re.sub(
        r"(?<!\w)(?:[A-Za-z]\.)+[A-Za-z]\.?(?!\w)",
        lambda m: m.group().replace(".", ""),
        text,
    )
    text = text.casefold().replace("&", " and ")
    text = re.sub(r"[^\w\s]|_", " ", text)
    return re.sub(r"\s+", " ", text).strip()


COUNTRY_ALIASES: dict[str, str] = {}

for country in pycountry.countries:
    for field in ("name", "official_name", "common_name"):
        name = getattr(country, field, None)
        if name:
            COUNTRY_ALIASES[normalize_location(name)] = country.alpha_2


def _alias_group(code: str, *names: str) -> None:
    for name in names:
        COUNTRY_ALIASES[normalize_location(name)] = code


# Names not reliably covered by the canonical ISO names.
_ALIAS_GROUPS = {
    "US": ("US", "USA", "U.S.", "U.S.A.", "America", "United States of America"),
    "GB": ("UK", "U.K.", "Great Britain", "Britain", "United Kingdom"),
    "AE": ("UAE", "U.A.E.", "Emirates", "United Arab Emirates"),
    "IN": ("Bharat", "Hindustan", "India"),
    "LK": ("Sri Lanka", "Srilanka", "Ceylon"),
    "BN": ("Brunei", "Brunei Darussalam"),
    "MM": ("Myanmar", "Burma"),
    "KH": ("Cambodia", "Kampuchea"),
    "TH": ("Thailand", "Siam"),
    "VN": ("Vietnam", "Viet Nam"),
    "LA": ("Laos", "Lao PDR", "Lao People's Democratic Republic"),
    "CN": ("China", "PR China", "PRC", "Mainland China", "People's Republic of China"),
    "KR": ("South Korea", "Republic of Korea", "ROK"),
    "KP": ("North Korea", "DPRK", "Democratic People's Republic of Korea"),
    "TW": ("Taiwan", "Republic of China"),
    "HK": ("Hong Kong", "Hongkong"),
    "MO": ("Macau", "Macao"),
    "TL": ("East Timor", "Timor Leste", "Timor-Leste"),
    "SA": ("Saudi Arabia", "KSA", "Kingdom of Saudi Arabia"),
    "IR": ("Iran", "Persia", "Islamic Republic of Iran"),
    "SY": ("Syria", "Syrian Arab Republic"),
    "PS": ("Palestine", "State of Palestine", "Palestinian Territories"),
    "TR": ("Turkey", "Türkiye", "Turkiye", "Republic of Türkiye"),
    "RU": ("Russia", "Russian Federation"),
    "KG": ("Kyrgyzstan", "Kirghizstan", "Kyrgyz Republic"),
    "CZ": ("Czechia", "Czech Republic"),
    "SK": ("Slovakia", "Slovak Republic"),
    "NL": ("Netherlands", "The Netherlands", "Holland"),
    "DE": ("Germany", "Deutschland"),
    "ES": ("Spain", "España", "Espana"),
    "GR": ("Greece", "Hellas"),
    "CH": ("Switzerland", "Schweiz", "Suisse", "Svizzera"),
    "IE": ("Ireland", "Republic of Ireland", "Éire"),
    "MD": ("Moldova", "Republic of Moldova"),
    "BA": ("Bosnia", "Bosnia and Herzegovina", "Bosnia Herzegovina"),
    "MK": ("North Macedonia", "Macedonia"),
    "XK": ("Kosovo",),  # Airport-data convention, not an official ISO assignment.
    "VA": ("Vatican", "Vatican City", "Holy See"),
    "FO": ("Faroe Islands", "Faeroe Islands"),
    "AX": ("Åland Islands", "Aland Islands"),
    "SJ": ("Svalbard", "Svalbard and Jan Mayen"),
    "BR": ("Brazil", "Brasil"),
    "BO": ("Bolivia", "Plurinational State of Bolivia"),
    "VE": ("Venezuela", "Bolivarian Republic of Venezuela"),
    "FK": ("Falkland Islands", "Malvinas"),
    "BS": ("Bahamas", "The Bahamas"),
    "GM": ("Gambia", "The Gambia"),
    "CI": ("Ivory Coast", "Côte d'Ivoire", "Cote d Ivoire", "Cote Divoire"),
    "CV": ("Cape Verde", "Cabo Verde"),
    "CD": ("DR Congo", "DRC", "Democratic Republic of the Congo", "Democratic Republic of Congo",
           "Congo Kinshasa", "Zaire"),
    "CG": ("Republic of the Congo", "Republic of Congo", "Congo Brazzaville"),
    "TZ": ("Tanzania", "United Republic of Tanzania"),
    "SZ": ("Eswatini", "Swaziland"),
    "ET": ("Ethiopia", "Abyssinia"),
    "ST": ("São Tomé and Príncipe", "Sao Tome and Principe"),
    "GW": ("Guinea Bissau", "Guinea-Bissau"),
    "RE": ("Réunion", "Reunion Island", "Reunion"),
    "SH": ("Saint Helena", "St Helena", "Saint Helena Ascension and Tristan da Cunha"),
    "PG": ("Papua New Guinea", "PNG"),
    "FM": ("Micronesia", "Federated States of Micronesia"),
    "NZ": ("New Zealand", "Aotearoa"),
    "CW": ("Curaçao", "Curacao"),
    "VI": ("US Virgin Islands", "U.S. Virgin Islands", "United States Virgin Islands"),
    "VG": ("British Virgin Islands", "BVI"),
    "TC": ("Turks and Caicos", "Turks and Caicos Islands"),
    "TT": ("Trinidad and Tobago", "Trinidad"),
    "LC": ("Saint Lucia", "St Lucia"),
    "KN": ("Saint Kitts and Nevis", "St Kitts and Nevis"),
    "VC": ("Saint Vincent and the Grenadines", "St Vincent", "Saint Vincent"),
    "BL": ("Saint Barthélemy", "Saint Barthelemy", "St Barts", "St Barths"),
    "MF": ("Saint Martin", "St Martin"),
    "SX": ("Sint Maarten", "Dutch Saint Martin"),
    "PM": ("Saint Pierre and Miquelon", "St Pierre and Miquelon"),
    "CC": ("Cocos Islands", "Cocos Keeling Islands", "Keeling Islands"),
    "PN": ("Pitcairn", "Pitcairn Islands"),
    "BQ": ("Caribbean Netherlands", "Bonaire Sint Eustatius and Saba"),
    "UM": ("US Minor Outlying Islands", "United States Minor Outlying Islands"),
}

for _code, _names in _ALIAS_GROUPS.items():
    _alias_group(_code, *_names)

# These bare names do not identify one country unambiguously.
AMBIGUOUS_COUNTRIES = {"korea", "congo"}
for _name in AMBIGUOUS_COUNTRIES:
    COUNTRY_ALIASES.pop(_name, None)

# Country alpha-2 codes are only used for isolated location fields, never
# scanned in prose ("in", "to", "is", "us", etc. are ordinary words too).
ISO_ALPHA2 = {country.alpha_2 for country in pycountry.countries} | {"XK"}


# ---------------------------------------------------------------------------
# Preferred airports: one representative gateway per country or territory.
# They are defaults, not claims of largest/busiest airports or direct service.
# Airports missing from the installed dataset are ignored.
# ---------------------------------------------------------------------------

COUNTRY_MAIN_AIRPORT = {
    # South Asia
    "AF": "KBL", "BD": "DAC", "BT": "PBH", "IN": "DEL", "LK": "CMB",
    "MV": "MLE", "NP": "KTM", "PK": "ISB",
    # East and Southeast Asia
    "BN": "BWN", "CN": "PEK", "HK": "HKG", "ID": "CGK", "JP": "NRT",
    "KH": "KTI", "KP": "FNJ", "KR": "ICN", "LA": "VTE", "MM": "RGN",
    "MN": "UBN", "MO": "MFM", "MY": "KUL", "PH": "MNL", "SG": "SIN",
    "TH": "BKK", "TL": "DIL", "TW": "TPE", "VN": "SGN",
    # Middle East and Central Asia
    "AE": "DXB", "AM": "EVN", "AZ": "GYD", "BH": "BAH", "GE": "TBS",
    "IL": "TLV", "IQ": "BGW", "IR": "IKA", "JO": "AMM", "KG": "BSZ",
    "KW": "KWI", "KZ": "ALA", "LB": "BEY", "OM": "MCT", "QA": "DOH",
    "SA": "JED", "SY": "DAM", "TJ": "DYU", "TM": "ASB", "TR": "IST",
    "UZ": "TAS", "YE": "ADE",
    # Europe
    "AL": "TIA", "AT": "VIE", "AX": "MHQ", "BA": "SJJ", "BE": "BRU",
    "BG": "SOF", "BY": "MSQ", "CH": "ZRH", "CY": "LCA", "CZ": "PRG",
    "DE": "FRA", "DK": "CPH", "EE": "TLL", "ES": "MAD", "FI": "HEL",
    "FO": "FAE", "FR": "CDG", "GB": "LHR", "GG": "GCI", "GI": "GIB",
    "GR": "ATH", "HR": "ZAG", "HU": "BUD", "IE": "DUB", "IM": "IOM",
    "IS": "KEF", "IT": "FCO", "JE": "JER", "LT": "VNO", "LU": "LUX",
    "LV": "RIX", "MD": "RMO", "ME": "TGD", "MK": "SKP", "MT": "MLA",
    "NL": "AMS", "NO": "OSL", "PL": "WAW", "PT": "LIS", "RO": "OTP",
    "RS": "BEG", "RU": "SVO", "SE": "ARN", "SI": "LJU", "SJ": "LYR",
    "SK": "BTS", "UA": "KBP", "XK": "PRN",
    # North and Central America
    "BZ": "BZE", "CA": "YYZ", "CR": "SJO", "GL": "GOH", "GT": "GUA",
    "HN": "SAP", "MX": "MEX", "NI": "MGA", "PA": "PTY", "SV": "SAL", "US": "JFK",
    # Caribbean and Atlantic territories
    "AG": "ANU", "AI": "AXA", "AW": "AUA", "BB": "BGI", "BL": "SBH",
    "BM": "BDA", "BQ": "BON", "BS": "NAS", "CU": "HAV", "CW": "CUR",
    "DM": "DOM", "DO": "SDQ", "GD": "GND", "GP": "PTP", "HT": "PAP",
    "JM": "MBJ", "KN": "SKB", "KY": "GCM", "LC": "UVF", "MF": "SFG",
    "MQ": "FDF", "MS": "MNI", "PM": "FSP", "PR": "SJU", "SX": "SXM",
    "TC": "PLS", "TT": "POS", "VC": "SVD", "VG": "EIS", "VI": "STT",
    # South America
    "AR": "EZE", "BO": "VVI", "BR": "GRU", "CL": "SCL", "CO": "BOG",
    "EC": "UIO", "FK": "MPN", "GF": "CAY", "GY": "GEO", "PE": "LIM",
    "PY": "ASU", "SR": "PBM", "UY": "MVD", "VE": "CCS",
    # North Africa
    "DZ": "ALG", "EG": "CAI", "EH": "EUN", "LY": "MJI", "MA": "CMN",
    "SD": "PZU", "SS": "JUB", "TN": "TUN",
    # West and Central Africa
    "BF": "OUA", "BJ": "COO", "CD": "FIH", "CF": "BGF", "CG": "BZV",
    "CI": "ABJ", "CM": "DLA", "CV": "RAI", "GA": "LBV", "GH": "ACC",
    "GM": "BJL", "GN": "CKY", "GQ": "SSG", "GW": "OXB", "LR": "ROB",
    "ML": "BKO", "MR": "NKC", "NE": "NIM", "NG": "LOS", "SL": "FNA",
    "SN": "DSS", "ST": "TMS", "TD": "NDJ", "TG": "LFW",
    # East and Southern Africa
    "AO": "NBJ", "BI": "BJM", "BW": "GBE", "DJ": "JIB", "ER": "ASM",
    "ET": "ADD", "KE": "NBO", "KM": "HAH", "LS": "MSU", "MG": "TNR",
    "MU": "MRU", "MW": "LLW", "MZ": "MPM", "NA": "WDH", "RE": "RUN",
    "RW": "KGL", "SC": "SEZ", "SH": "HLE", "SO": "MGQ", "SZ": "SHO",
    "TZ": "DAR", "UG": "EBB", "YT": "DZA", "ZA": "JNB", "ZM": "LUN", "ZW": "HRE",
    # Oceania and Indian/Pacific Ocean territories
    "AS": "PPG", "AU": "SYD", "CC": "CCK", "CK": "RAR", "CX": "XCH",
    "FJ": "NAN", "FM": "PNI", "GU": "GUM", "KI": "TRW", "MH": "MAJ",
    "MP": "SPN", "NC": "NOU", "NF": "NLK", "NR": "INU", "NU": "IUE",
    "NZ": "AKL", "PF": "PPT", "PG": "POM", "PW": "ROR", "SB": "HIR",
    "TO": "TBU", "TV": "FUN", "VU": "VLI", "WF": "WLS", "WS": "APW",
}

# Preferred airport mappings for prominent cities and travel destinations.
# Multiple names for the same city are intentional.
_CITY_GROUPS = {
    # India
    "DEL": "delhi|new delhi|ncr", "BOM": "mumbai|bombay",
    "CCU": "kolkata|calcutta", "BLR": "bengaluru|bangalore",
    "MAA": "chennai|madras", "HYD": "hyderabad", "AMD": "ahmedabad",
    "PNQ": "pune|poona", "GOI": "goa|dabolim|panaji|panjim",
    "GOX": "mopa|north goa", "COK": "kochi|cochin|ernakulam",
    "TRV": "thiruvananthapuram|trivandrum", "CCJ": "kozhikode|calicut",
    "CNN": "kannur", "IXE": "mangalore|mangaluru",
    "JAI": "jaipur", "JDH": "jodhpur", "UDR": "udaipur", "JSA": "jaisalmer",
    "LKO": "lucknow", "VNS": "varanasi|banaras|benares|kashi",
    "IXD": "prayagraj|allahabad", "AGR": "agra", "KNU": "kanpur",
    "PAT": "patna", "GAY": "gaya|bodh gaya", "DBR": "darbhanga",
    "BBI": "bhubaneswar", "RPR": "raipur", "IXR": "ranchi",
    "GAU": "guwahati|gauhati", "IXB": "bagdogra|siliguri|darjeeling",
    "DIB": "dibrugarh", "IMF": "imphal", "IXS": "silchar", "SHL": "shillong",
    "AJL": "aizawl", "DMU": "dimapur", "IXA": "agartala",
    "ATQ": "amritsar", "IXC": "chandigarh", "SXR": "srinagar",
    "IXL": "leh|ladakh", "IXJ": "jammu", "DED": "dehradun",
    "DHM": "dharamshala|dharamsala|kangra|mcleod ganj", "KUU": "kullu|manali",
    "BHO": "bhopal", "IDR": "indore", "NAG": "nagpur",
    "JLR": "jabalpur", "HSR": "rajkot",
    "STV": "surat", "BDQ": "vadodara|baroda", "ISK": "nashik",
    "IXU": "aurangabad|chhatrapati sambhajinagar",
    "VGA": "vijayawada", "VTZ": "visakhapatnam|vizag",
    "TIR": "tirupati", "CJB": "coimbatore", "IXM": "madurai",
    "TRZ": "tiruchirappalli|trichy", "MYQ": "mysore|mysuru",
    "IXZ": "port blair|sri vijaya puram|andaman islands",
    "AGX": "agatti|lakshadweep", "RDP": "durgapur|asansol",
    # South Asia
    "DAC": "dhaka|dacca", "CGP": "chittagong|chattogram",
    "ZYL": "sylhet", "CXB": "coxs bazar|cox s bazar",
    "KTM": "kathmandu", "PKR": "pokhara", "PBH": "paro|thimphu",
    "CMB": "colombo", "MLE": "male|malé", "KHI": "karachi",
    "LHE": "lahore", "ISB": "islamabad|rawalpindi", "PEW": "peshawar",
    "KBL": "kabul",
    # East Asia
    "NRT": "tokyo|narita", "HND": "haneda",
    "KIX": "osaka|kyoto|kansai", "NGO": "nagoya", "CTS": "sapporo",
    "FUK": "fukuoka", "OKA": "okinawa|naha", "HIJ": "hiroshima",
    "PEK": "beijing|peking", "PKX": "beijing daxing|daxing",
    "PVG": "shanghai|pudong", "SHA": "hongqiao", "CAN": "guangzhou|canton",
    "SZX": "shenzhen", "TFU": "chengdu", "CTU": "chengdu shuangliu",
    "CKG": "chongqing", "XIY": "xian|xi an|xi'an", "HGH": "hangzhou",
    "KMG": "kunming", "XMN": "xiamen", "WUH": "wuhan",
    "TAO": "qingdao", "NKG": "nanjing", "TSN": "tianjin",
    "DLC": "dalian", "HRB": "harbin", "HAK": "haikou", "SYX": "sanya",
    "URC": "urumqi", "LXA": "lhasa", "HKG": "hong kong|hongkong",
    "MFM": "macau|macao", "TPE": "taipei|taoyuan", "TSA": "songshan",
    "KHH": "kaohsiung", "ICN": "seoul|incheon", "GMP": "gimpo",
    "PUS": "busan|pusan", "CJU": "jeju", "FNJ": "pyongyang",
    "UBN": "ulaanbaatar|ulan bator",
    # Southeast Asia
    "SIN": "singapore", "KUL": "kuala lumpur|kl", "PEN": "penang|george town malaysia",
    "LGK": "langkawi", "BKI": "kota kinabalu", "KCH": "kuching", "JHB": "johor bahru",
    "BKK": "bangkok|suvarnabhumi", "DMK": "don mueang",
    "HKT": "phuket", "CNX": "chiang mai", "CEI": "chiang rai",
    "KBV": "krabi", "USM": "koh samui|ko samui", "UTP": "pattaya",
    "SGN": "ho chi minh city|ho chi minh|saigon", "HAN": "hanoi",
    "DAD": "da nang|danang|hoi an", "PQC": "phu quoc", "CXR": "nha trang",
    "CGK": "jakarta", "DPS": "bali|denpasar|ubud",
    "SUB": "surabaya", "YIA": "yogyakarta|jogja", "BDO": "bandung",
    "KNO": "medan", "UPG": "makassar", "LOP": "lombok",
    "MNL": "manila", "CEB": "cebu", "DVO": "davao", "CRK": "clark|angeles city",
    "MPH": "boracay|caticlan", "PPS": "puerto princesa|palawan",
    "KTI": "phnom penh|techo", "SAI": "siem reap|angkor wat",
    "VTE": "vientiane", "LPQ": "luang prabang", "RGN": "yangon|rangoon",
    "MDL": "mandalay", "BWN": "bandar seri begawan", "DIL": "dili",
    # Middle East / Central Asia
    "DXB": "dubai", "DWC": "dubai world central|al maktoum",
    "AUH": "abu dhabi", "SHJ": "sharjah", "RKT": "ras al khaimah",
    "DOH": "doha", "JED": "jeddah|mecca|makkah", "RUH": "riyadh",
    "MED": "medina|madinah", "DMM": "dammam", "MCT": "muscat",
    "SLL": "salalah", "KWI": "kuwait city", "BAH": "manama",
    "AMM": "amman", "AQJ": "aqaba", "TLV": "tel aviv",
    "BEY": "beirut", "BGW": "baghdad", "EBL": "erbil", "BSR": "basra",
    "IKA": "tehran", "MHD": "mashhad", "SYZ": "shiraz",
    "DAM": "damascus", "IST": "istanbul", "SAW": "sabiha gokcen",
    "ESB": "ankara", "AYT": "antalya", "ADB": "izmir", "NAV": "cappadocia|nevsehir",
    "GYD": "baku", "TBS": "tbilisi", "BUS": "batumi",
    "EVN": "yerevan", "ALA": "almaty", "NQZ": "astana|nur sultan",
    "TAS": "tashkent", "SKD": "samarkand", "BHK": "bukhara",
    "BSZ": "bishkek", "DYU": "dushanbe", "ASB": "ashgabat",
    # Europe
    "LHR": "london|heathrow|england", "LGW": "gatwick", "STN": "stansted",
    "LTN": "luton", "LCY": "london city", "MAN": "manchester",
    "BHX": "birmingham", "EDI": "edinburgh|scotland", "GLA": "glasgow",
    "BFS": "belfast|northern ireland", "CWL": "cardiff|wales",
    "BRS": "bristol", "LPL": "liverpool", "NCL": "newcastle upon tyne",
    "DUB": "dublin", "ORK": "cork", "SNN": "shannon",
    "CDG": "paris|charles de gaulle", "ORY": "orly", "NCE": "nice",
    "LYS": "lyon", "MRS": "marseille", "BOD": "bordeaux", "TLS": "toulouse",
    "NTE": "nantes", "SXB": "strasbourg", "FRA": "frankfurt",
    "BER": "berlin", "MUC": "munich|munchen", "HAM": "hamburg",
    "DUS": "dusseldorf", "CGN": "cologne|koln", "STR": "stuttgart",
    "HAJ": "hanover|hannover", "NUE": "nuremberg|nurnberg",
    "AMS": "amsterdam|schiphol", "RTM": "rotterdam", "EIN": "eindhoven",
    "BRU": "brussels|bruxelles", "CRL": "charleroi", "LUX": "luxembourg city",
    "ZRH": "zurich|zürich", "GVA": "geneva|geneve", "BSL": "basel",
    "VIE": "vienna|wien", "SZG": "salzburg", "INN": "innsbruck",
    "FCO": "rome|roma|fiumicino", "CIA": "ciampino",
    "MXP": "milan|milano|malpensa", "LIN": "linate", "VCE": "venice|venezia",
    "FLR": "florence|firenze", "NAP": "naples|napoli",
    "BLQ": "bologna", "PSA": "pisa", "TRN": "turin|torino",
    "PMO": "palermo", "CTA": "catania",
    "MAD": "madrid", "BCN": "barcelona", "AGP": "malaga", "SVQ": "seville|sevilla",
    "VLC": "valencia", "ALC": "alicante", "BIO": "bilbao", "PMI": "palma|mallorca",
    "IBZ": "ibiza", "TFS": "tenerife", "LPA": "gran canaria|las palmas",
    "LIS": "lisbon|lisboa", "OPO": "porto|oporto", "FAO": "faro|algarve",
    "FNC": "madeira|funchal", "PDL": "azores|ponta delgada",
    "ATH": "athens", "SKG": "thessaloniki", "HER": "heraklion|crete",
    "JTR": "santorini", "JMK": "mykonos", "RHO": "rhodes", "CFU": "corfu",
    "CPH": "copenhagen|kobenhavn", "BLL": "billund",
    "ARN": "stockholm", "GOT": "gothenburg|goteborg",
    "OSL": "oslo", "BGO": "bergen", "TOS": "tromso", "TRD": "trondheim",
    "HEL": "helsinki", "RVN": "rovaniemi|lapland",
    "KEF": "reykjavik|keflavik", "PRG": "prague|praha",
    "BUD": "budapest", "WAW": "warsaw|warszawa", "KRK": "krakow",
    "GDN": "gdansk", "WRO": "wroclaw", "BTS": "bratislava",
    "OTP": "bucharest", "CLJ": "cluj napoca", "SOF": "sofia", "VAR": "varna",
    "BEG": "belgrade", "ZAG": "zagreb", "SPU": "split", "DBV": "dubrovnik",
    "LJU": "ljubljana", "SJJ": "sarajevo", "TIA": "tirana",
    "SKP": "skopje", "TGD": "podgorica", "TIV": "tivat", "PRN": "pristina",
    "MLA": "valletta", "LCA": "larnaca", "PFO": "paphos", "TLL": "tallinn",
    "RIX": "riga", "VNO": "vilnius", "RMO": "chisinau|chișinău",
    "MSQ": "minsk", "KBP": "kyiv|kiev", "LWO": "lviv", "ODS": "odesa|odessa",
    "SVO": "moscow|sheremetyevo", "DME": "domodedovo", "VKO": "vnukovo",
    "LED": "saint petersburg|st petersburg", "KZN": "kazan",
    "AER": "sochi", "VVO": "vladivostok",
    # North America
    "JFK": "new york|new york city|nyc", "EWR": "newark",
    "LGA": "laguardia", "LAX": "los angeles", "SFO": "san francisco",
    "ORD": "chicago|ohare|o hare", "MDW": "chicago midway",
    "IAD": "washington dc|washington d c|dulles", "DCA": "reagan national",
    "BOS": "boston", "MIA": "miami", "FLL": "fort lauderdale",
    "MCO": "orlando", "TPA": "tampa", "ATL": "atlanta",
    "DFW": "dallas|fort worth", "DAL": "dallas love field",
    "IAH": "houston", "AUS": "austin", "SAT": "san antonio",
    "SEA": "seattle", "PDX": "portland oregon", "DEN": "denver",
    "LAS": "las vegas", "PHX": "phoenix", "SAN": "san diego",
    "SJC": "san jose california", "SMF": "sacramento", "SLC": "salt lake city",
    "MSP": "minneapolis|saint paul", "DTW": "detroit",
    "PHL": "philadelphia", "PIT": "pittsburgh", "CLT": "charlotte",
    "BNA": "nashville", "MSY": "new orleans", "IND": "indianapolis",
    "CLE": "cleveland", "CMH": "columbus ohio", "MCI": "kansas city",
    "STL": "saint louis|st louis", "HNL": "honolulu|oahu|hawaii",
    "OGG": "maui", "ANC": "anchorage", "FAI": "fairbanks",
    "YYZ": "toronto|pearson", "YTZ": "toronto island",
    "YVR": "vancouver", "YUL": "montreal", "YYC": "calgary",
    "YEG": "edmonton", "YOW": "ottawa", "YWG": "winnipeg", "YHZ": "halifax",
    "YQB": "quebec city", "YYJ": "victoria british columbia",
    "MEX": "mexico city", "CUN": "cancun|cancún", "GDL": "guadalajara",
    "MTY": "monterrey", "PVR": "puerto vallarta", "SJD": "los cabos|cabo san lucas",
    "TIJ": "tijuana", "MID": "merida mexico",
    # Central America, Caribbean, South America
    "GUA": "guatemala city", "SAL": "san salvador", "SJO": "san jose costa rica",
    "PTY": "panama city panama", "MGA": "managua", "BZE": "belize city",
    "HAV": "havana", "VRA": "varadero", "NAS": "nassau", "MBJ": "montego bay",
    "KIN": "kingston jamaica", "SJU": "san juan puerto rico",
    "PUJ": "punta cana", "SDQ": "santo domingo", "PAP": "port au prince",
    "BGI": "bridgetown", "POS": "port of spain", "AUA": "oranjestad",
    "CUR": "willemstad", "GCM": "grand cayman",
    "GRU": "sao paulo|são paulo", "CGH": "congonhas", "GIG": "rio de janeiro",
    "SDU": "santos dumont", "BSB": "brasilia", "SSA": "salvador bahia",
    "FOR": "fortaleza", "REC": "recife", "MAO": "manaus", "IGU": "foz do iguacu",
    "EZE": "buenos aires|ezeiza", "AEP": "aeroparque",
    "COR": "cordoba argentina", "MDZ": "mendoza", "BRC": "bariloche",
    "SCL": "santiago chile", "IPC": "easter island|rapa nui",
    "LIM": "lima", "CUZ": "cusco|cuzco", "AQP": "arequipa",
    "BOG": "bogota|bogotá", "MDE": "medellin", "CTG": "cartagena", "CLO": "cali",
    "UIO": "quito", "GYE": "guayaquil", "GPS": "galapagos",
    "VVI": "santa cruz bolivia", "LPB": "la paz bolivia",
    "MVD": "montevideo", "ASU": "asuncion", "CCS": "caracas",
    "GEO": "georgetown guyana", "PBM": "paramaribo", "CAY": "cayenne",
    # Africa
    "CAI": "cairo", "HRG": "hurghada", "SSH": "sharm el sheikh",
    "LXR": "luxor", "ASW": "aswan", "ALY": "alexandria egypt",
    "CMN": "casablanca", "RAK": "marrakech|marrakesh", "RBA": "rabat",
    "FEZ": "fez|fes", "TNG": "tangier", "AGA": "agadir",
    "ALG": "algiers", "TUN": "tunis", "DJE": "djerba", "MJI": "tripoli libya",
    "NBO": "nairobi", "MBA": "mombasa", "ADD": "addis ababa",
    "EBB": "entebbe|kampala", "DAR": "dar es salaam", "JRO": "kilimanjaro|arusha",
    "ZNZ": "zanzibar", "KGL": "kigali", "BJM": "bujumbura",
    "JNB": "johannesburg|joburg", "CPT": "cape town", "DUR": "durban",
    "PLZ": "port elizabeth|gqeberha", "WDH": "windhoek", "GBE": "gaborone",
    "LUN": "lusaka", "LVI": "livingstone", "HRE": "harare", "VFA": "victoria falls",
    "MPM": "maputo", "NBJ": "luanda", "LLW": "lilongwe",
    "LOS": "lagos", "ABV": "abuja", "ACC": "accra", "DSS": "dakar",
    "ABJ": "abidjan", "BJL": "banjul", "FNA": "freetown", "ROB": "monrovia",
    "BKO": "bamako", "DLA": "douala", "NSI": "yaounde", "FIH": "kinshasa",
    "BZV": "brazzaville", "LBV": "libreville", "TNR": "antananarivo",
    "MRU": "port louis|mauritius island", "SEZ": "mahe|mahé",
    "RUN": "saint denis reunion", "JIB": "djibouti city",
    # Oceania
    "SYD": "sydney", "MEL": "melbourne", "BNE": "brisbane", "PER": "perth",
    "ADL": "adelaide", "CBR": "canberra", "OOL": "gold coast",
    "CNS": "cairns", "HBA": "hobart", "DRW": "darwin",
    "AKL": "auckland", "WLG": "wellington", "CHC": "christchurch", "ZQN": "queenstown",
    "NAN": "nadi", "SUV": "suva", "POM": "port moresby", "PPT": "papeete|tahiti|bora bora gateway",
    "BOB": "bora bora", "NOU": "noumea", "GUM": "guam", "APW": "apia",
    "VLI": "port vila", "TBU": "nukualofa|nuku alofa",
}

CITY_MAIN_AIRPORT = {
    normalize_location(city): iata
    for iata, names in _CITY_GROUPS.items()
    if iata in AIRPORTS
    for city in names.split("|")
}

# Backward-compatible alternatives for older versions of airportsdata.
for _country_code, _new_code, _old_code in (
    ("KG", "BSZ", "FRU"),
    ("KH", "KTI", "PNH"),
    ("AO", "NBJ", "LAD"),
    ("MD", "RMO", "KIV"),
):
    if _new_code not in AIRPORTS and _old_code in AIRPORTS:
        COUNTRY_MAIN_AIRPORT[_country_code] = _old_code
        for _city_alias in _CITY_GROUPS.get(_new_code, "").split("|"):
            if _city_alias:
                CITY_MAIN_AIRPORT[normalize_location(_city_alias)] = _old_code

for _new_code, _old_code in (("DBR", "DBG"), ("ALY", "HBE"), ("HSR", "RAJ")):
    if _new_code not in AIRPORTS and _old_code in AIRPORTS:
        for _city_alias in _CITY_GROUPS.get(_new_code, "").split("|"):
            if _city_alias:
                CITY_MAIN_AIRPORT[normalize_location(_city_alias)] = _old_code


def _airport_country(airport: dict) -> str:
    """Account for territories filed under the parent country in airportsdata."""
    country = str(airport.get("country") or "").upper()
    subdivision = normalize_location(str(airport.get("subd") or ""))
    territorial_subdivisions = {
        ("US", "puerto rico"): "PR",
        ("US", "virgin islands"): "VI",
        ("NO", "svalbard"): "SJ",
    }
    if country == "FI" and str(airport.get("iata") or "").upper() == "MHQ":
        return "AX"
    return territorial_subdivisions.get((country, subdivision), country)


# Validate curated country preferences against the dataset's country field.
COUNTRY_MAIN_AIRPORT = {
    country: iata
    for country, iata in COUNTRY_MAIN_AIRPORT.items()
    if iata in AIRPORTS and _airport_country(AIRPORTS[iata]) == country
}


# ---------------------------------------------------------------------------
# Airport indexes and location resolution
# ---------------------------------------------------------------------------

_COUNTRY_AIRPORTS: dict[str, list[str]] = defaultdict(list)
_CITY_AIRPORTS: dict[str, list[str]] = defaultdict(list)
_NAME_AIRPORTS: dict[str, list[str]] = defaultdict(list)

for _iata, _airport in AIRPORTS.items():
    _country = _airport_country(_airport)
    _city = normalize_location(str(_airport.get("city") or ""))
    _airport_name = normalize_location(str(_airport.get("name") or ""))

    if _country:
        _COUNTRY_AIRPORTS[_country].append(_iata)
    if _city:
        _CITY_AIRPORTS[_city].append(_iata)
    if _airport_name:
        _NAME_AIRPORTS[_airport_name].append(_iata)


class RouteResolutionError(ValueError):
    """Raised when a request cannot be safely resolved into airport filters."""


def airport_country_matches(airport: dict, country_code: str) -> bool:
    return _airport_country(airport) == country_code.upper()


def _rank_airport(iata: str) -> tuple[int, int, str]:
    """Deterministic fallback; airportsdata has no passenger-volume rankings."""
    airport = AIRPORTS[iata]
    name = str(airport.get("name") or "").casefold()
    international = bool(re.search(r"\b(?:international|intl)\b", name))
    low_priority = bool(re.search(r"\b(?:heliport|seaplane|military|air base|air force)\b", name))
    return (-int(international), int(low_priority), iata)


def _choose_airport(candidates: list[str]) -> Optional[str]:
    return min(candidates, key=_rank_airport) if candidates else None


def get_best_airport_for_country(country_code: str) -> Optional[str]:
    country_code = country_code.upper()
    return COUNTRY_MAIN_AIRPORT.get(country_code) or _choose_airport(
        _COUNTRY_AIRPORTS.get(country_code, [])
    )


# Remove language around a location, not words inside its actual name.
def clean_text(text: str) -> str:
    text = normalize_location(text)
    text = re.sub(r"\b\d+\s*(?:days?|nights?|weeks?|months?)\b", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    prefix = (
        r"^(?:(?:please|kindly|can you|could you|i want to|i would like to|"
        r"i need to|we want to|we need to|i am planning|help me|"
        r"show me|show|find me|find|search for|search|look up|give me|"
        r"tell me|list|check|plan|book|travel to|fly to|visit|"
        r"going to|a|an|the|cheap|cheapest|best|live|available|direct|"
        r"international|domestic|flight|flights|tickets?|trip|travel|"
        r"status|information|info|about|for|to)\b\s*)+"
    )
    suffix = (
        r"(?:\s+\b(?:trip|travel|itinerary|flights?|tickets?|flight info|"
        r"flight status|flight information|information|info|please|thanks|"
        r"today|tomorrow|tonight|next week|next month))+$"
    )
    return re.sub(suffix, "", re.sub(prefix, "", text)).strip()


# Compiled alias matcher. Longer overlapping names win automatically.
# Do not search for short codes or generic words in free-form prose.
_PROSE_EXCLUDED = {"us", "uk", "kl", "in", "to", "is", "no", "go", "the", "a"}
_COUNTRY_TERMS = set(COUNTRY_ALIASES) | AMBIGUOUS_COUNTRIES
_CITY_TERMS = set(CITY_MAIN_AIRPORT)
_PROSE_TERMS = {
    value for value in _COUNTRY_TERMS | _CITY_TERMS
    if len(value) >= 3 and value not in _PROSE_EXCLUDED
}
# UK is a common country abbreviation even in ordinary travel phrases.
_PROSE_TERMS.add("uk")


def _compile_terms(terms: set[str]) -> re.Pattern:
    alternatives = "|".join(
        re.escape(term) for term in sorted(terms, key=lambda x: (-len(x), x))
    )
    return re.compile(r"(?<!\w)(?:" + alternatives + r")(?!\w)")


_LOCATION_PATTERN = _compile_terms(_PROSE_TERMS)
_COUNTRY_PATTERN = _compile_terms(
    {name for name in _COUNTRY_TERMS if len(name) >= 3} | {"uk"}
)


def country_name_to_code(text: str) -> Optional[str]:
    """Resolve a country name/alias, or an unambiguous mention in prose."""
    key = normalize_location(text)
    if key in AMBIGUOUS_COUNTRIES:
        return None
    if key in COUNTRY_ALIASES:
        return COUNTRY_ALIASES[key]
    if re.fullmatch(r"[A-Za-z]{2}", text.strip()):
        code = text.strip().upper()
        return code if code in ISO_ALPHA2 else None
    # ISO-3 codes accepted by this country-specific helper.
    if re.fullmatch(r"[A-Z]{3}", text.strip()):
        country = pycountry.countries.get(alpha_3=text.strip())
        if country:
            return country.alpha_2

    matches = [m.group() for m in _COUNTRY_PATTERN.finditer(key)]
    if any(m in AMBIGUOUS_COUNTRIES for m in matches):
        return None
    codes = {COUNTRY_ALIASES[m] for m in matches if m in COUNTRY_ALIASES}
    return next(iter(codes)) if len(codes) == 1 else None


def _exact_location(key: str, country: Optional[str] = None) -> Optional[str]:
    """Lookup only exact normalized city, airport, country or IATA fields."""
    if not key:
        return None

    if key in AMBIGUOUS_COUNTRIES:
        raise RouteResolutionError(f"Please specify which {key.title()} you mean.")

    def country_ok(iata: str) -> bool:
        return not country or airport_country_matches(AIRPORTS[iata], country)

    # Common country abbreviations take priority over colliding IATA codes
    # such as USA (a real airport code).
    alias = COUNTRY_ALIASES.get(key)
    if alias and not country:
        return get_best_airport_for_country(alias)

    iata = key.upper()
    if re.fullmatch(r"[a-z]{3}", key) and iata in AIRPORTS and country_ok(iata):
        return iata

    preferred = CITY_MAIN_AIRPORT.get(key)
    if preferred and country_ok(preferred):
        return preferred

    candidates = list(dict.fromkeys(
        _CITY_AIRPORTS.get(key, []) + _NAME_AIRPORTS.get(key, [])
    ))
    candidates = [item for item in candidates if country_ok(item)]

    if candidates:
        countries = {_airport_country(AIRPORTS[item]) for item in candidates}
        if len(countries) > 1:
            alternatives = ", ".join(sorted(c for c in countries if c))
            raise RouteResolutionError(
                f"'{key}' exists in multiple countries ({alternatives}). "
                "Please provide the country or IATA code."
            )
        regions = {
            normalize_location(str(AIRPORTS[item].get("subd") or ""))
            for item in candidates
            if AIRPORTS[item].get("subd")
        }
        if len(regions) > 1:
            raise RouteResolutionError(
                f"'{key}' matches multiple regions ({', '.join(sorted(regions))}). "
                "Please provide the state/region or an exact airport IATA code."
            )
        return _choose_airport(candidates)

    if not country and key.upper() in ISO_ALPHA2 and len(key) == 2:
        return get_best_airport_for_country(key.upper())

    return None


def resolve_location_to_iata(location: str) -> Optional[str]:
    """Resolve a country, city, airport name or IATA code without guessing."""
    if not location or not location.strip():
        return None

    raw = normalize_location(location)

    # First preserve exact names like 'The Bahamas' and 'Nice'.
    result = _exact_location(raw)
    if result:
        return result

    # City + country or city + region + country. Country codes are
    # accepted as isolated trailing tokens (Paris US, Delhi IN).
    qualifiers = [
        (match.start(), COUNTRY_ALIASES.get(match.group()))
        for match in _COUNTRY_PATTERN.finditer(raw)
        if match.end() == len(raw) and match.start() > 0
    ]
    suffix = re.search(r"\s+([a-z]{2})$", raw)
    if suffix and suffix.group(1).upper() in ISO_ALPHA2:
        qualifiers.append((suffix.start(), suffix.group(1).upper()))

    for start, code in qualifiers:
        if not code:
            continue
        city = re.sub(r"\s+in(?: the)?$", "", raw[:start].strip())
        city = re.sub(r"\s+the$", "", city).strip()
        city = clean_text(city)
        result = _exact_location(city, code)
        if result:
            return result

        # E.g. Paris Texas USA: match an exact city and exact subdivision.
        words = city.split()
        for split in range(len(words) - 1, 0, -1):
            city_name = " ".join(words[:split])
            region = " ".join(words[split:])
            matches = [
                iata for iata in _CITY_AIRPORTS.get(city_name, [])
                if airport_country_matches(AIRPORTS[iata], code)
                and normalize_location(str(AIRPORTS[iata].get("subd") or "")) == region
            ]
            if matches:
                return _choose_airport(matches)

        if city in _CITY_AIRPORTS or city in CITY_MAIN_AIRPORT:
            return None

    key = clean_text(location)
    if key != raw:
        return _exact_location(key)
    return None


def find_location_mentions(query: str) -> list[str]:
    """Locate known names in textual order; do not split longer aliases."""
    q = normalize_location(query)
    mentions = [match.group() for match in _LOCATION_PATTERN.finditer(q)]

    # Only standalone, originally uppercase IATA codes in free-form prose.
    # Avoid matching a common country abbreviation as an airport.
    if not mentions:
        for code in re.findall(r"\b[A-Z]{3}\b", query):
            if code in AIRPORTS and normalize_location(code) not in COUNTRY_ALIASES:
                mentions.append(code)
    return mentions


# ---------------------------------------------------------------------------
# Route parsing and validation
# ---------------------------------------------------------------------------

_GLOBAL_QUERIES = {
    "all countries", "all country flight info", "all country flights",
    "all countries flight info", "all countries flights",
    "global flights", "global flight", "global live flights",
    "worldwide flights", "worldwide flight", "all flights", "all flight",
    "all live flights", "all flights worldwide", "all global flights",
}

# Stop location segments at explicit itinerary/date/budget modifiers.
_QUALIFIER = re.compile(
    r"\s+(?:on\s+\d|on\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b|"
    r"for\s+\d|under\s+(?:\d|rs\b|inr\b|usd\b|₹|\$)|"
    r"including\b|with\s+(?:hotels?|a\s+budget|sightseeing|meals?)\b|"
    r"budget\b|departing\b|leaving\b|returning\b|"
    r"next\s+(?:week|month|year)\b|tomorrow\b|today\b|tonight\b|"
    r"on\s+(?:january|february|march|april|may|june|july|august|september|october|november|december)\b)",
    re.IGNORECASE,
)


def _trim_segment(text: str) -> str:
    return _QUALIFIER.split(text, maxsplit=1)[0].strip(" \t\r\n?!;")


def _require_location(text: str, role: str) -> str:
    iata = resolve_location_to_iata(_trim_segment(text))
    if not iata:
        raise RouteResolutionError(
            f"Could not resolve {role} '{text.strip()}' to an airport. "
            "Please provide a specific city, country or valid IATA code."
        )
    return iata


def _default_origin() -> str:
    if DEFAULT_ORIGIN_IATA not in AIRPORTS:
        raise RouteResolutionError(
            "DEFAULT_ORIGIN_IATA is invalid. Set it to a valid IATA airport code in .env."
        )
    return DEFAULT_ORIGIN_IATA


def _validate_route(dep: Optional[str], arr: Optional[str]) -> tuple[Optional[str], Optional[str]]:
    if dep and arr and dep == arr:
        raise RouteResolutionError("Departure and arrival airports must be different.")
    return dep, arr


def parse_route(query: str) -> tuple[Optional[str], Optional[str]]:
    """Resolve a route; (None, None) is reserved for explicit global requests.

    Explicit 'from X' and 'to Y' are one-sided searches. A standalone
    destination or destination-only trip uses DEFAULT_ORIGIN_IATA.
    Invalid and ambiguous input raises RouteResolutionError.
    """
    if not isinstance(query, str) or not query.strip():
        raise RouteResolutionError("Please enter a flight route or destination.")

    q = normalize_location(query)
    # Normalization is safe for tokens and avoids truncating U.S.A. or St. Louis.
    if q in _GLOBAL_QUERIES or re.sub(
        r"^(?:(?:please|show me|show|list|find|search for|give me)\s+)+", "", q
    ) in _GLOBAL_QUERIES:
        return None, None

    # Strip polite lead-ins that would otherwise be mistaken for route words.
    q = re.sub(
        r"^(?:(?:please|kindly|can you|could you|i want to|i would like to|"
        r"i need to|we want to|help me|show me|find me|give me|tell me)\s+)+", "", q
    )
    # Both-direction patterns. Last 'to' inside a lead-in is not a city.
    match = re.search(r"\bfrom\s+(.+?)\s+to\s+(.+)$", q)
    if match:
        return _validate_route(
            _require_location(match.group(1), "departure"),
            _require_location(match.group(2), "destination"),
        )

    match = re.search(r"\bto\s+(.+?)\s+from\s+(.+)$", q)
    if match:
        return _validate_route(
            _require_location(match.group(2), "departure"),
            _require_location(match.group(1), "destination"),
        )

    # 'Japan trip from Bangladesh' versus 'flights from Bangladesh'.
    match = re.search(r"\bfrom\s+(.+)$", q)
    if match:
        dep = _require_location(match.group(1), "departure")
        prefix = clean_text(q[:match.start()])
        if prefix:
            # Remove generic words remaining after normalization.
            prefix = re.sub(r"\b(?:all|live|available|direct|international|domestic)\b", " ", prefix).strip()
        arr = _require_location(prefix, "destination") if prefix else None
        return _validate_route(dep, arr)

    # 'Kolkata to Tokyo', 'flights to Tokyo', 'travel to Tokyo'.
    match = re.search(r"\bto\s+(.+)$", q)
    if match:
        arr = _require_location(match.group(1), "destination")
        prefix = clean_text(q[:match.start()])
        prefix = re.sub(r"\b(?:all|live|available|direct|international|domestic|fly|going)\b", " ", prefix).strip()
        dep = _require_location(prefix, "departure") if prefix else None
        return _validate_route(dep, arr)

    # A plain airport/city/country, possibly surrounded by travel words.
    # This also supports less common cities from the airport database.
    if q in {"in", "to", "is", "no", "it", "at", "as", "am", "be", "do", "my", "so", "go"} and query.strip().islower():
        raise RouteResolutionError("Please enter a city, country or uppercase airport code.")
    arr = resolve_location_to_iata(_trim_segment(q))
    if arr:
        return _validate_route(_default_origin(), arr)

    mentions = find_location_mentions(query)
    if len(mentions) == 1:
        # Only accept a mention if the rest of the query is recognizable
        # travel language, rather than ignoring an unknown route endpoint.
        remainder = _LOCATION_PATTERN.sub(" ", q, count=1)
        remainder = clean_text(remainder)
        if not remainder:
            arr = _require_location(mentions[0], "destination")
            return _validate_route(_default_origin(), arr)

    if len(mentions) >= 2:
        raise RouteResolutionError(
            "Multiple locations were detected. Please use 'from ORIGIN to DESTINATION'."
        )

    raise RouteResolutionError(
        "Could not identify a flight route. Try 'from Kolkata to Tokyo', "
        "'flights to Japan', or 'all global flights'."
    )


# ---------------------------------------------------------------------------
# AviationStack flight status integration (compatible with search_flights)
# ---------------------------------------------------------------------------

def _obj(value) -> dict:
    return value if isinstance(value, dict) else {}


def format_flight(flight: dict) -> str:
    flight = _obj(flight)
    airline = _obj(flight.get("airline")).get("name") or "Unknown airline"
    flight_number = _obj(flight.get("flight")).get("iata") or "Unknown flight number"
    status = flight.get("flight_status") or "Unknown"
    dep, arr = _obj(flight.get("departure")), _obj(flight.get("arrival"))

    def airport_block(label: str, data: dict) -> str:
        delay = data.get("delay")
        delay_text = f"{delay} minutes" if delay is not None else "N/A"
        return "\n".join([
            f"{label}:",
            f"- Airport: {data.get('airport') or 'Unknown'}",
            f"- IATA: {data.get('iata') or 'Unknown'}",
            f"- Terminal: {data.get('terminal') or 'N/A'}",
            f"- Gate: {data.get('gate') or 'N/A'}",
            f"- Scheduled: {data.get('scheduled') or 'Unknown'}",
            f"- Delay: {delay_text}",
        ])

    return (
        f"Airline: {airline}\nFlight: {flight_number}\nStatus: {status}\n\n"
        + airport_block("Departure", dep)
        + "\n\n"
        + airport_block("Arrival", arr)
    )


def _route_label(dep: Optional[str], arr: Optional[str]) -> str:
    if dep and arr:
        return f"Flight status from {dep} to {arr}"
    if dep:
        return f"Flight status from {dep}"
    if arr:
        return f"Flight status to {arr}"
    return "Global flight status"


def search_flights(query: str, limit: int = 10) -> str:
    """Retrieve current flight-status records; never fabricate fares/routes."""
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
        return "Flight search error: limit must be an integer between 1 and 100."

    try:
        dep_iata, arr_iata = parse_route(query)
    except RouteResolutionError as exc:
        return f"Flight search needs clarification: {exc}"

    if not API_KEY:
        return "Flight API error: AVIATIONSTACK_API_KEY is missing from .env."

    params = {"access_key": API_KEY, "limit": limit}
    if dep_iata:
        params["dep_iata"] = dep_iata
    if arr_iata:
        params["arr_iata"] = arr_iata

    try:
        response = requests.get(
            BASE_URL, params=params, timeout=(10, 30), verify=certifi.where()
        )
    except requests.exceptions.Timeout:
        return "Flight API request timed out. Please try again later."
    except requests.exceptions.RequestException:
        # Exception URLs may contain the API key; never expose them.
        return "Flight API connection failed. Check your network and try again."

    try:
        data = response.json()
    except ValueError:
        return f"Flight API returned an invalid response (HTTP {response.status_code})."

    if not isinstance(data, dict):
        return "Flight API returned an unexpected response format."

    if data.get("error"):
        error = _obj(data["error"])
        code = str(error.get("code") or "Unknown").replace(API_KEY, "[redacted]")
        message = str(error.get("message") or "Unknown API error").replace(API_KEY, "[redacted]")
        return f"Flight API error:\nCode: {code}\nMessage: {message}"

    if not response.ok:
        return f"Flight API request failed (HTTP {response.status_code})."

    records = data.get("data")
    if not isinstance(records, list):
        return "Flight API returned an unexpected flight data format."

    records = [record for record in records if isinstance(record, dict)]
    label = _route_label(dep_iata, arr_iata)

    # An empty response is not evidence that the route never operates.
    if not records:
        return (
            f"No flight-status records found. Search: {label}.\n"
            "This may reflect the API's coverage, plan or current availability. "
            "AviationStack does not provide ticket prices or booking availability."
        )

    formatted = [format_flight(record) for record in records[:limit]]
    return (
        f"{label}\n\n"
        + "\n\n---\n\n".join(formatted)
        + "\n\nNote: This is flight-status data. Requested travel dates, ticket prices "
        "and booking availability are not verified by this tool."
    )


if __name__ == "__main__":
    # Offline smoke tests; no API credentials or paid API calls required.
    examples = [
        "Find flights from Kolkata to Switzerland",
        "New York to South Korea",
        "Flights from U.S.A. to Türkiye",
        "Plan a 7 days Japan trip from Bangladesh",
        "flights to Iceland",
        "Bali",
        "all country flight info",
        "from Atlantis to Japan",
    ]
    print(f"Country aliases: {len(COUNTRY_ALIASES)}")
    print(f"Preferred country gateways: {len(COUNTRY_MAIN_AIRPORT)}")
    print(f"Preferred city/destination aliases: {len(CITY_MAIN_AIRPORT)}")
    print(f"IATA airport records: {len(AIRPORTS)}\n")

    for query in examples:
        try:
            print(f"{query:50} -> {parse_route(query)}")
        except RouteResolutionError as exc:
            print(f"{query:50} -> {exc}")
