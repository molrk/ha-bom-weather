"""Which coastal waters forecast covers each coastal forecast town.

BOM's town list has no coast for these towns. This was worked out from BOM's marine zone map
(IDM00003), for towns within 20 km of the water. Each zone has its own small forecast file.
"""

# {marine zone: (forecast product, numbers of the towns closest to it)}
COASTS = {
    "NSW_MW001": ("IDN11012", "013 087 234 331"),  # Eden Coast
    "NSW_MW002": ("IDN11011", "011 098 149"),  # Batemans Coast
    "NSW_MW003": ("IDN11010", "001 014 075 105 258 268 276"),  # Illawarra Coast
    "NSW_MW004": ("IDN11009", "237 262 273"),  # Sydney Coast
    "NSW_MW005": ("IDN11008", "102 191 214 215 216 220 257 283"),  # Hunter Coast
    "NSW_MW006": ("IDN11007", "051 073 119 136 231"),  # Macquarie Coast
    "NSW_MW007": ("IDN11006", "033 228 232"),  # Coffs Coast
    "NSW_MW008": ("IDN11005", "006 023 097 148 161 264"),  # Byron Coast
    "NSW_MW009": ("IDN11013", "028 054 082 111 131 132 139 239 272 282"),  # Sydney Enclosed Waters
    "NT_MW001": ("IDD11032", "011 059"),  # Beagle Bonaparte Coast
    "NT_MW002": ("IDD11033", "012 095 121"),  # North Tiwi Coast
    "NT_MW004": ("IDD11035", "007 068 096 097 101 125 139"),  # Arafura Coast
    "NT_MW005": ("IDD11036", "008 074 104 146"),  # Gove Peninsula Coast
    "NT_MW006": ("IDD11037", "019 021 032 115"),  # Roper Groote Coast
    "NT_MW007": (  # Darwin Harbour
        "IDD10112",
        "001 009 028 029 030 046 052 076 077 087 105 106 138",
    ),
    "QLD_MW001": ("IDQ11300", "133"),  # South East Gulf of Carpentaria
    "QLD_MW002": ("IDQ11301", "023 032"),  # North East Gulf of Carpentaria
    "QLD_MW003": ("IDQ11302", "024"),  # Torres Strait
    "QLD_MW004": ("IDQ11303", "233"),  # Peninsula Coast
    "QLD_MW005": ("IDQ11314", "070"),  # Cooktown Coast
    "QLD_MW006": ("IDQ11304", "006 058 104 254"),  # Cairns Coast
    "QLD_MW007": ("IDQ11305", "022 033 100"),  # Townsville Coast
    "QLD_MW008": ("IDQ11306", "016 048 059 093 235"),  # Mackay Coast
    "QLD_MW009": ("IDQ11308", "005 010 222"),  # Capricornia Coast
    "QLD_MW010": ("IDQ11312", "013 017"),  # Hervey Bay
    "QLD_MW012": ("IDQ11310", "002 053 136 138"),  # Sunshine Coast Waters
    "QLD_MW013": ("IDQ11313", "001 050 062 082 123 134 148 227"),  # Moreton Bay
    "QLD_MW014": ("IDQ11311", "003 071 072 092 137 151"),  # Gold Coast Waters
    "SA_MW001": ("IDS11061", "036"),  # Far West Coast
    "SA_MW002": ("IDS11062", "005 063"),  # Upper West Coast
    "SA_MW003": ("IDS11063", "008"),  # Lower West Coast
    "SA_MW005": ("IDS11068", "016 023 025 041 043 055 105"),  # Spencer Gulf
    "SA_MW006": ("IDS11069", "001 013 014 035 121"),  # Gulf St Vincent
    "SA_MW007": ("IDS11070", "026 051 095"),  # Investigator Strait
    "SA_MW008": ("IDS11065", "015 054"),  # South Central Coast
    "SA_MW009": ("IDS11066", "074"),  # Upper South East Coast
    "SA_MW010": ("IDS11067", "046"),  # Lower South East Coast
    "TAS_MW001": ("IDT12320", "023 034 050"),  # Far North West Coast
    "TAS_MW002": (  # Central North Coast
        "IDT12321",
        "002 004 012 016 026 048 061 099 102 103 104 106 111 112 127 134 145",
    ),
    "TAS_MW003": ("IDT12322", "051"),  # East of Flinders Island
    "TAS_MW004": ("IDT12324", "001 133"),  # Upper East Coast
    "TAS_MW005": ("IDT12325", "033 040 055 116"),  # Lower East Coast
    "TAS_MW006": ("IDT12326", "042 114"),  # South East Coast
    "TAS_MW007": ("IDT12327", "141"),  # South West Coast
    "TAS_MW008": ("IDT12328", "044 052 107"),  # Central West Coast
    "TAS_MW009": ("IDT12323", "146"),  # Banks Strait and Franklin Sound
    "TAS_MW011": ("IDT12430", "013 018 101 128"),  # Channel
    "TAS_MW012": ("IDT12420", "021 039 108 109 110 115 129"),  # Derwent Estuary
    "TAS_MW013": ("IDT12450", "006 105 131"),  # Frederick Henry Bay and Norfolk Bay
    "VIC_MW001": ("IDV10251", "028 059 060 077 079"),  # West Coast
    "VIC_MW002": ("IDV10252", "001 010 081 134"),  # Central Coast
    "VIC_MW003": ("IDV10253", "080"),  # Central Gippsland Coast
    "VIC_MW004": ("IDV10254", "035 040 054"),  # East Gippsland Coast
    "VIC_MW005": ("IDV10460", "003 023 025 037 042 044 078 110 203"),  # Port Phillip
    "VIC_MW006": ("IDV10461", "013 017 056 062 144"),  # Western Port
    "VIC_MW007": ("IDV19300", "004 064"),  # Gippsland Lakes
    "WA_MW001": ("IDW11200", "034 063"),  # North Kimberley Coast
    "WA_MW002": ("IDW11210", "002 025 075 226 283"),  # West Kimberley Coast
    "WA_MW003": ("IDW11220", "010 015 056 192"),  # Pilbara Coast East
    "WA_MW004": ("IDW11230", "007 051 179"),  # Pilbara Coast West
    "WA_MW005": ("IDW11240", "021"),  # Ningaloo Coast
    "WA_MW006": ("IDW11250", "005 023"),  # Gascoyne Coast
    "WA_MW007": ("IDW11260", "008 031 033 195 219"),  # Geraldton Coast
    "WA_MW008": ("IDW11270", "118"),  # Lancelin Coast
    "WA_MW010": ("IDW11290", "003 004 105"),  # Bunbury Geographe Coast
    "WA_MW011": ("IDW11300", "018 042 170 260"),  # Leeuwin Coast
    "WA_MW012": ("IDW11310", "001 024 227"),  # Albany Coast
    "WA_MW013": ("IDW11320", "006 183 203"),  # Esperance Coast
    "WA_MW014": ("IDW11330", "026"),  # Eucla Coast
    "WA_MW015": ("IDW11400", "012 028 030 055 057 058 060 259 261"),  # Perth Local Waters
    "WA_MW016": ("IDW11410", "032 044 053"),  # Melville Waters
}


def coast_of(town):
    """Return (marine zone, forecast product) for a forecast town such as NSW_PT131, if coastal."""
    state, number = town.split("_PT")
    for zone, (product, towns) in COASTS.items():
        if zone.startswith(state) and number in towns.split():
            return zone, product
    return None, None
