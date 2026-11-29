# Index structure: (section, main entry, main regex, [(sub entry, regex or [AND regexes]), ...], see_also)
# Regexes are matched case-insensitively against the text of each page.
# A sub-entry given as a list means ALL patterns must appear on the same page.

S1 = "Section 1: Destinations"
S2 = "Section 2: Passion Categories"
S3 = "Section 3: Frameworks and Models"
S4 = "Section 4: Key Concepts"

E = []
def e(sec, name, rx, subs=(), see=None):
    E.append(dict(sec=sec, name=name, rx=rx, subs=list(subs), see=see))

# ---------------- SECTION 1: DESTINATIONS ----------------
e(S1, "Abu Dhabi, United Arab Emirates", r"Abu Dhabi", [
  ("Abu Dhabi Falconry Heritage Centre, world’s first dedicated falconry heritage centre", [r"Abu Dhabi", r"falcon"]),
])
e(S1, "AlUla, Saudi Arabia", r"AlUla", [
  ("dark sky astronomy programme", [r"AlUla", r"dark sk|astronom|stargaz"]),
  ("Hafawa cultural positioning, SOAR anchor", [r"AlUla", r"Hafawa|SOAR"]),
  ("dark sky cluster (with Atacama and Aoraki Mackenzie)", [r"AlUla", r"Atacama", r"Aoraki"]),
])
e(S1, "Aoraki Mackenzie, New Zealand", r"Aoraki", [
  ("IDA Gold Tier dark sky reserve", [r"Aoraki", r"Gold Tier|(?-i:IDA)|International Dark Sky Reserve"]),
  ("dark sky cluster (with AlUla and Atacama)", [r"Aoraki", r"AlUla", r"Atacama"]),
])
e(S1, "Atacama Desert, Chile", r"Atacama", [
  ("SPACE observatory programmes, astrophotography", [r"Atacama", r"(?-i:SPACE)|observator|astrophotograph"]),
  ("dark sky cluster (with AlUla and Aoraki Mackenzie)", [r"Atacama", r"AlUla", r"Aoraki"]),
])
e(S1, "Augusta National, United States", r"Augusta", [
  ("The Masters, Witness mode reference case for infrastructure serving peak-event spectators", [r"Augusta|Masters", r"Witness"]),
  ("Innovation: The Augusta National Witness Model", r"Augusta National Witness Model|Witness Model"),
])
e(S1, "Australia", r"Australia|Great Barrier Reef", [
  ("Great Barrier Reef, Become a Guardian of the Reef campaign", r"Great Barrier Reef|Guardian of the Reef"),
  ("conservation loop named explicitly in campaign messaging", [r"Great Barrier Reef|Guardian of the Reef", r"conservation loop"]),
])
e(S1, "Barbados", r"Barbados", [
  ("rum heritage programme, OTA leakage analysis", [r"Barbados|Bridgetown", r"\brum\b", r"(?-i:\bOTA)|leakage"]),
  ("rum masters, USD 800 per workshop day", [r"\brum\b", r"800"]),
  ("inter-ministerial coalition, stakeholder alignment", [r"Barbados|rum", r"inter-ministerial|ministries"]),
    ])
e(S1, "Barcelona, Spain", r"Barcelona", [
  ("15.6 million visitors, 1.6 million residents, resident protests", [r"Barcelona", r"million|protest"]),
])
e(S1, "Bayan-Ölgii Province, Mongolia", r"Bayan", [
  ("berkutchi eagle hunting tradition, Golden Eagle Festival", [r"Bayan|berkutchi", r"eagle"]),
], see="Mongolia")
e(S1, "Bermuda", r"Bermuda", [
  ("kiteboarding campaign, single-community targeting, Bermuda Tourism Authority 2018", [r"Bermuda", r"kite"]),
])
e(S1, "Bhutan", r"Bhutan", [
  ("Gross National Happiness framework, Sustainable Development Fee", [r"Bhutan", r"Gross National Happiness|Sustainable Development Fee|\bSDF\b"]),
  ("proof of concept for purpose-before-profit at national scale", [r"Bhutan", r"purpose"]),
  ("Happiness Is a Place campaign, High Value Low Impact policy", r"Happiness Is a Place|High Value,? Low Impact"),
])
e(S1, "Bordeaux, France", r"Bordeaux", [
  ("En Primeur barrel tastings, Scholar mode", r"En Primeur"),
])
e(S1, "Bridgetown, Barbados", r"Bridgetown", [
  ("hotel GM revenue flow presentation, BTMI CEO", [r"Bridgetown|Barbados", r"general manager|(?-i:\bGM\b)"]),
])
e(S1, "Costa Rica", r"Costa Rica", [
  ("more than 930 bird species, over 25 per cent of territory protected", [r"Costa Rica", r"\b9[0-9]0\b|species"]),
  ("birdwatching visitors becoming conservation donors", [r"Costa Rica", r"bird", r"donor|conservation"]),
  ("Conservation Loop case", [r"Costa Rica", r"Conservation Loop"]),
  ("Resplendent Quetzal, San Gerardo de Dota", r"Quetzal|San Gerardo"),
])
e(S1, "Cusco, Peru", r"Cusco", [
  ("culinary heritage (with Lima)", [r"Cusco", r"Lima|culinar|food"]),
])
e(S1, "Eje Cafetero, Colombia", r"Eje Cafetero|Coffee Cultural Landscape", [
  ("UNESCO coffee cultural landscape, Coffee Circuit mini case", r"Coffee Cultural Landscape|Coffee Circuit"),
  ("coffee and birdwatching dual-passion destination", [r"Colombia", r"bird", r"coffee"]),
])
e(S1, "Ericeira, Portugal", r"Ericeira", [
  ("World Surfing Reserve designation, one of 12 globally", r"World Surfing Reserve"),
  ("bold positioning, coastal development restrictions", [r"Ericeira", r"development|bold"]),
])
e(S1, "Faroe Islands", r"Faroe", [
  ("Closed for Maintenance, Open for Voluntourism, Visit Faroe Islands 2019", r"Closed for Maintenance"),
  ("Five-Gate Authenticity Filter applied as policy", [r"Faroe", r"Gate"]),
])
e(S1, "Gobi Desert, Mongolia", r"Gobi", [
  ("dark sky infrastructure gap, cautionary example of genuine asset without visitor infrastructure", [r"Gobi", r"infrastructure|dark sk"]),
], see="Mongolia")
e(S1, "Greater Mekong Subregion", r"Mekong", [
  ("Experience Mekong, Mekong Moments and Mekong Minis campaigns", r"Experience Mekong|Mekong Moments|Mekong Mini"),
  ("six-country region: Thailand, Viet Nam, Cambodia, Lao PDR, Myanmar, Yunnan Province", [r"Mekong", r"six (countries|governments|nations)|Viet Nam|Lao PDR"]),
  ])
e(S1, "Hampshire, England", r"Hampshire|River Test|Houghton Club|chalk stream", [
  ("chalk streams, River Test", r"chalk stream|River Test"),
  ("Houghton Club, restricted membership since 1822", r"Houghton Club"),
  ("Houghton Club, peer advocacy economy", [r"Houghton", r"advoca|ambassador|recommend"]),
  ("River Test, Frederic Halford, dry fly heritage", r"Halford|dry fly|dry-fly"),
])
e(S1, "Havana, Cuba", r"Havana", [
  ("cautionary case: music tourism collapse when mass tourism replaced community", [r"Havana", r"music"]),
])
e(S1, "Indonesia", r"Indonesia", [
  ("Marcus, photography advocate, 47 bookings, zero formal arrangement", r"Marcus"),
])
e(S1, "Kaffa, Ethiopia", r"Kaffa", [
  ("Kaffa Biosphere Reserve, wild Coffea arabica forest", [r"Kaffa", r"Biosphere|wild|forest|arabica"]),
], see="Yirgacheffe, Ethiopia")
e(S1, "Kingston, Jamaica", r"Kingston|Jamaica", [
  ("reggae heritage, Tuff Gong Studios, Bob Marley Museum", r"Tuff Gong|Bob Marley"),
  ("UNESCO intangible heritage inscription 2018", [r"reggae|Jamaica", r"UNESCO|intangible"]),
  ("vinyl collector diaspora advocacy network", r"vinyl|diaspora"),
])
e(S1, "Kobe, Japan", r"\bKobe\b|\bNada\b", [
  ("Nada-Gogou Sake District Walk, organised sake brewery district tour in Japan", r"\bNada\b|Gogou|sake district"),
])
e(S1, "Lima, Peru", r"\bLima\b", [
  ("culinary heritage, gastrodiplomacy", [r"\bLima\b|Peru", r"gastrodiplomacy|culinary"]),
  ("Gastón Acurio, Peru’s generation of chefs as cultural ambassadors", r"Acurio"),
])
e(S1, "Luang Prabang, Laos", r"Luang Prabang", [
  ("alms-giving ceremony observed by five hundred tourists: performance replacing practice", r"alms"),
  ("silk-weaving village, 2019 field observation: tour group versus direct booking", [r"Luang Prabang", r"silk|weav"]),
])
e(S1, "Michoacán, Mexico", r"Michoac|Monarch Butterfly", [
  ("Monarch Butterfly Biosphere Reserve, mini case", r"Monarch"),
])
e(S1, "Mongolia", r"Mongolia", [
  ("eagle hunting heritage, Bayan-Ölgii, GIZ consultancy 2019", [r"Mongolia", r"eagle"]),
  ("dark sky and nomadic wisdom positioning", [r"Mongolia|Gobi", r"nomad"]),
  ("purpose-before-passion pivot, GIZ workshop Ulaanbaatar 2019", r"Ulaanbaatar|\bGIZ\b"),
])
e(S1, "Monterey Bay, California", r"Monterey", [
  ("whale watching industry, founding commercial model for the conservation loop", [r"Monterey", r"whale"]),
])
e(S1, "Morocco", r"Morocc", [
  ("Souss-Massa argan oil women’s cooperatives, food provenance innovation", r"argan|Souss"),
])
e(S1, "Murano, Italy", r"Murano", [
  ("Consorzio Promovetro Murano, Maestro Vetraio certification", r"Promovetro|Vetraio"),
])
e(S1, "New Orleans, United States", r"New Orleans", [
  ("Jazz Fest, Frenchmen Street, Witness mode case", r"Jazz Fest|Frenchmen|Jazz & Heritage|Jazz and Heritage"),
])
e(S1, "New Zealand", r"New Zealand", [
  ("Tourism New Zealand, Come Find Your 100% Pure New Zealand campaign", r"100% Pure|Tourism New Zealand"),
])
e(S1, "Outer Hebrides, Scotland", r"Outer Hebrides|Harris Tweed", [
  ("Harris Tweed Act 1993, Gate 5 authenticity governance in legislative form", r"Harris Tweed"),
])
e(S1, "Palau", r"Palau", [
  ("Palau Pledge, visitors sign pledge to nation’s children", r"Palau Pledge"),
])
e(S1, "Paris, France", r"Paris", [
  ("Urban Beekeeping Heritage Trail, monument honey, Opéra Garnier and Notre-Dame hives", r"Garnier|Notre-Dame|urban beekeeping"),
])
e(S1, "Rajasthan, India", r"Rajasthan|Bagru", [
  ("block printing heritage, Bagru Chhipa community, field observation 2017", r"Bagru|Chhipa|block print"),
])
e(S1, "Rwanda", r"Rwanda", [
  ("mountain gorilla trekking, USD 1,500 permit, up to 96 permits per day", [r"gorilla", r"1,500|permit|\b96\b"]),
  ("conservation funding in the hundreds of millions of dollars since the mid-2000s", [r"gorilla|Rwanda", r"hundreds of millions|millions of dollars"]),
  ("mountain gorilla population recovery", [r"gorilla", r"population"]),
  ("community revenue sharing", [r"Rwanda|gorilla|park", r"revenue[- ]sharing|revenue to neighbouring|neighbouring communities"]),
  ("COVID conservation resilience, donation-funded during zero visits", [r"Rwanda|gorilla", r"COVID|pandemic"]),
])
e(S1, "St Andrews, Scotland", r"St Andrews", [
  ("all four passion modes simultaneously: Practitioner, Witness, Pilgrim, Scholar", [r"St Andrews", r"Practitioner", r"Witness", r"Pilgrim", r"Scholar"]),
  ("Links Trust ballot for Practitioners, Swilcan Bridge for Pilgrims", r"Links Trust|ballot|Swilcan"),
  ("British Golf Museum for Scholars, Open Championship for Witnesses", r"British Golf Museum|Open Championship|R&A"),
])
e(S1, "Salvador da Bahia, Brazil", r"Salvador", [
  ("Fundação Mestre Bimba, capoeira lineage, Pilgrim mode case", r"Mestre Bimba|capoeira"),
])
e(S1, "Santorini, Greece", r"Santorini", [
  ("over a million cruise passengers a year, infrastructure strain", [r"Santorini", r"cruise|resident"]),
  ("cruise ship economics: gross revenue versus net loss calculation", [r"Santorini|cruise", r"net|gross"]),
])
e(S1, "Saudi Arabia", r"Saudi", [
  ("Hafawa, moral obligation of a host, SOAR Strength", r"Hafawa"),
  ], see="AlUla, Saudi Arabia")
e(S1, "Shaolin Temple, China", r"Shaolin", [
  ("cautionary case: 1,500 years of Chan Buddhist martial heritage", [r"Shaolin", r"1,500|Chan|Buddhis"]),
  ("commercial wushu replacement, practitioner community departure", [r"Shaolin", r"wushu|commerci|perform"]),
])
e(S1, "Singapore", r"Singapore", [
  ("Passion Made Possible, STB and Economic Development Board unified destination brand", r"Passion Made Possible"),
])
e(S1, "Slovenia", r"Sloven", [
  ("strategic air connectivity, city pairs for outdoor enthusiasts", [r"Sloven", r"air connectivity|route|airline|city pair"]),
  ("apitourism national programme, Radovljica beekeeping museum", r"Radovljica|apitourism"),
  ("higher per-visitor revenue from entry-level to advanced visitor tiers", [r"Sloven|beekeep|apitourism", r"Level [1-4]|per-visitor revenue|tier"]),
  ("Carniolan bee, APIMONDIA community connection", r"Carniolan|APIMONDIA"),
  ("full 4D Model progression, certified providers", [r"Sloven", r"4D"]),
])
e(S1, "Sweden", r"Sweden|Swedish", [
  ("Visit Sweden, The Edible Country campaign, 2019", r"Edible Country"),
])
e(S1, "Thailand", r"Thailand|\bThai\b", [
  ("Amazing Thailand Passion Ambassador Initiative", r"Passion Ambassador"),
  ("5Ps framework applied at national scale", [r"Thailand|\bThai\b", r"5Ps"]),
  ])
e(S1, "Utah, United States", r"\bUtah\b", [
  ("Dark Sky and Astrotourism campaign, Utah Office of Tourism", [r"\bUtah\b", r"dark sk|astro"]),
])
e(S1, "Venice, Italy", r"Venice", [
  ("day-tripper entry fee, volume management as primary problem", [r"Venice", r"fee|day-trip|day trip"]),
])
e(S1, "Yirgacheffe, Ethiopia", r"Yirgacheffe", [
  ("Coffea arabica genetic origin, specialty coffee destination", [r"Ethiopia", r"arabica|genetic|origin"]),
  ("Yirgacheffe Coffee Farmers Cooperative Union, washing station access", r"Cooperative Union|washing station"),
  ("Jimma Agricultural Research Centre germplasm collection", r"Jimma|germplasm"),
], see="Kaffa, Ethiopia")

# ---------------- SECTION 2: PASSION CATEGORIES ----------------
e(S2, "Apitourism and beekeeping heritage", r"apitourism|beekeep", [
  ("Slovenia national programme, higher revenue at advanced visitor levels", [r"Sloven", r"Level [1-4]|per-visitor revenue|tier"]),
  ("APIMONDIA congress, biennial global gathering", r"APIMONDIA"),
  ("Carniolan bee subspecies, geographic irreplaceability", r"Carniolan"),
  ("4D Model full progression, Slovenia anchor", [r"apitourism|beekeep", r"4D"]),
  ("Paris urban beekeeping, Opéra Garnier and Notre-Dame monument honey", r"Garnier|Notre-Dame|urban beekeeping"),
])
e(S2, "Astronomy and dark sky tourism", r"dark[- ]sk|astronom|astrotourism", [
  ("astrophotographer community, IDA certification system", r"astrophotograph|(?-i:\bIDA\b)|DarkSky International|certification"),
  ("AlUla, Atacama, Aoraki Mackenzie cluster", [r"AlUla", r"Atacama", r"Aoraki"]),
  ("peer-network cluster formation before institutional recognition", [r"dark sk|astro|cluster", r"before (any |the )?(institution|official|formal|tourism board)|peer network|peer-network"]),
  ("Gobi Desert, Mongolia: infrastructure gap cautionary example", [r"Gobi", r"dark sk|infrastructure"]),
  ("Utah dark sky parks cluster campaign", [r"\bUtah\b", r"dark sk|astro"]),
])
e(S2, "Birdwatching and ecotourism", r"birdwatch|birder|birding", [
  ("eBird platform, more than 2 billion observations", r"eBird"),
  ("Costa Rica: more than 930 species, National Birdwatching Route", [r"Costa Rica", r"bird"]),
  ("conservation loop: birders becoming conservation donors", [r"bird", r"Conservation Loop|donor"]),
  ("Colombia: more than 1,900 bird species", [r"Colombia", r"bird", r"species|record"]),
])
e(S2, "Capoeira heritage", r"capoeira", [
  ("Salvador da Bahia, Fundação Mestre Bimba, Pilgrim mode", r"Mestre Bimba|Salvador"),
])
e(S2, "Coffee origin heritage", r"coffee", [
  ("Ethiopia: genetic origin of Coffea arabica, Kaffa Biosphere Reserve", [r"Ethiopia|Kaffa|Yirgacheffe", r"coffee|arabica"]),
  ("Colombia: UNESCO coffee cultural landscape, Eje Cafetero", [r"Colombia|Eje Cafetero", r"coffee"]),
  ("Coffee Circuit mini case (Ethiopia and Colombia)", [r"Ethiopia|Yirgacheffe", r"Colombia"]),
])
e(S2, "Conservation and wildlife tourism", r"wildlife|conservation", [
  ("Rwanda gorilla trekking: conservation funded through permit revenue", [r"gorilla", r"permit"]),
  ("Rwanda COVID resilience: donors maintained funding at zero arrivals", [r"Rwanda|gorilla", r"COVID|pandemic"]),
  ("Costa Rica: birdwatchers becoming conservation investors", [r"Costa Rica", r"bird", r"conservation"]),
  ("Michoacán, Mexico: Monarch Butterfly Biosphere Reserve", r"Monarch"),
  ("Monterey Bay, California: whale watching conservation model", [r"Monterey", r"whale"]),
  ("Australia: Great Barrier Reef, Guardian of the Reef campaign", r"Great Barrier Reef|Guardian of the Reef"),
])
e(S2, "Culinary heritage and gastrodiplomacy", r"culinary|gastrodiplomacy|gastronom", [
  ("Lima, Peru: chefs as cultural ambassadors, tourism following credibility", [r"\bLima\b|Peru", r"chef"]),
  ("Sweden: Visit Sweden, The Edible Country campaign", r"Edible Country"),
  ("Morocco: Souss-Massa argan oil women’s cooperatives", r"argan|Souss"),
])
e(S2, "Eagle hunting and falconry", r"eagle hunt|falcon|berkutchi", [
  ("Bayan-Ölgii berkutchi tradition, UNESCO ICH", [r"Bayan|berkutchi", r"eagle"]),
  ("IAF global community, 110 associations in 87 countries", r"\bIAF\b|International Association for Falconry"),
  ("The Eagle Huntress documentary, 2016", r"Eagle Huntress"),
  ("Mongolia dark sky and nomadic wisdom (same geography)", [r"Mongolia|Gobi", r"nomad"]),
  ("Abu Dhabi Falconry Heritage Centre, falconry community", [r"Abu Dhabi", r"falcon"]),
])
e(S2, "Fine wine heritage", r"\bwine", [
  ("Bordeaux En Primeur, barrel tastings, Scholar mode case", r"En Primeur|Bordeaux"),
])
e(S2, "Fly fishing heritage", r"fly fish|fly-fish|angler|chalk stream", [
  ("Hampshire chalk streams, Houghton Club, River Test", r"chalk stream|Houghton Club|River Test"),
  ("Halford dry fly technique, 1880s, still in practice", r"Halford|dry fly|dry-fly"),
])
e(S2, "Glassblowing and artisan craft heritage", r"glassblow|glass-blow|Murano", [
  ("Murano, Italy: Consorzio Promovetro Murano, Maestro Vetraio certification", r"Promovetro|Vetraio"),
])
e(S2, "Golf heritage", r"\bgolf", [
  ("St Andrews, Old Course, all four passion modes demonstrated", [r"St Andrews", r"Old Course|four modes|all four"]),
  ("Links Trust ballot, pilgrimage to 18th fairway Swilcan Bridge", r"Links Trust|Swilcan"),
])
e(S2, "Jazz and blues heritage", r"\bjazz|\bblues\b", [
  ("New Orleans: Jazz Fest, Frenchmen Street, Witness mode", r"Jazz Fest|Frenchmen|New Orleans"),
])
e(S2, "Kiteboarding tourism", r"kiteboard|kitesurf", [
  ("Bermuda: single-community targeted campaign, Bermuda Tourism Authority", [r"Bermuda", r"kite"]),
])
e(S2, "Martial arts heritage", r"martial|kung fu|wushu", [
  ("Shaolin Temple, China: cautionary case, 1,500 years of Chan Buddhist martial heritage lost to commercial replacement", r"Shaolin"),
])
e(S2, "Reggae heritage", r"reggae", [
  ("Kingston, Jamaica: Tuff Gong, Bob Marley Museum, UNESCO 2018 inscription", r"Tuff Gong|Bob Marley"),
  ("vinyl collector networks, sound system culture, Rastafarian diaspora", r"vinyl|sound system|Rastafari|diaspora"),
])
e(S2, "Rum and spirits heritage", r"\brum\b|spirits", [
  ("Barbados: rum masters, USD 800 per workshop day", [r"\brum\b", r"800"]),
  ("rum heritage strategy, inter-ministerial coalition", [r"\brum\b", r"inter-ministerial|ministries|coalition"]),
  ("OTA extraction illustrated through rum tourism economics", [r"\brum\b", r"(?-i:\bOTA)|online travel|commission|leakage"]),
])
e(S2, "Sake heritage", r"\bsake\b", [
  ("Kobe, Japan: Nada-Gogou Sake District Walk", r"\bNada\b|Gogou|sake district"),
])
e(S2, "Surfing heritage", r"\bsurf(?!ace)", [
  ("Ericeira, Portugal: World Surfing Reserve, one of 12 globally", r"World Surfing Reserve|Ericeira"),
  ("coastal development restrictions to protect asset", [r"surf|Ericeira", r"coastal|development"]),
])
e(S2, "Textile heritage", r"textile|weav|silk|tweed|block print", [
  ("Rajasthan block printing, Bagru Chhipa community, mordanting knowledge", r"Bagru|Chhipa|mordant"),
  ("Thailand silk heritage, Ban Tha Sawang, Passion Ambassador anchor", r"Ban Tha Sawang"),
  ("Outer Hebrides, Scotland: Harris Tweed Act 1993, Gate 5 legislative governance", r"Harris Tweed"),
])

# ---------------- SECTION 3: FRAMEWORKS AND MODELS ----------------
e(S3, "Community Depth Index", r"Community Depth Index", [
  ("four dimensions: repeat and referral rates, revenue concentration, community-asset connection, crisis communication capacity", [r"Community Depth", r"dimension|concentration|crisis communication"]),
  ("measures destination resilience before a crisis arrives", [r"Community Depth", r"resilien|before (a|the) crisis"]),
])
e(S3, "Conservation Loop", r"Conservation Loop", [
  ("visit fee funds access; transformation converts visitor to advocate; advocacy recruits peers and funds conservation", [r"Conservation Loop", r"advoca"]),
  ("Costa Rica birdwatching anchor case", [r"Conservation Loop", r"Costa Rica"]),
])
e(S3, "Devotion Dividend Calculator", r"Devotion Dividend Calculator|the Calculator", [
  ("10,000 volume visitors versus 1,000 devoted visitors, modeled comparison", [r"10,000", r"1,000"]),
  ("stated-assumption projection; not empirically measured data", [r"Calculator", r"assumption"]),
])
e(S3, "Discovery to Advocacy Arc", r"Discovery to Advocacy|Discovery-to-Advocacy", [
  ("four levels: Discovery, Immersion, Mastery, Advocacy", [r"Discovery", r"Immersion", r"Mastery", r"Advocacy"]),
  ("Slovenia apitourism anchor: higher per-visitor revenue from Level 1 to Level 4", [r"Sloven|beekeep|apitourism", r"Level [1-4]|per-visitor revenue"]),
  ("applied to ambassador economy", [r"Discovery to Advocacy|Discovery-to-Advocacy", r"ambassador"]),
])
e(S3, "Five-Gate Authenticity Filter", r"Five-Gate|Five Gate|Authenticity Filter", [
  ("applied before product launch, not after negative reviews", [r"Five-Gate|Authenticity Filter|Gate", r"launch|before"]),
  ("cross-referenced by mode in Four Modes chapter", [r"(?-i:Gate [1-5]|Five-Gate|Authenticity Filter)", r"Practitioner|Witness|Pilgrim|Scholar"]),
  ("Shaolin Temple cautionary case, Rajasthan and Murano mini cases", [r"Gate", r"Shaolin|Bagru|Murano"]),
  ("Faroe Islands: Closed for Maintenance policy as Gate applied at governance level", [r"Faroe", r"Gate"]),
  ("Outer Hebrides: Harris Tweed Act 1993, Gate 5 in legislative form", r"Harris Tweed"),
])
e(S3, "Four Armies of Advocates", r"Four Armies|four armies", [
  ("Community Connectors, Content Creators, Experience Enhancers, Revenue Referrers", r"Community Connector|Content Creator|Experience Enhancer|Revenue Referrer"),
  ("Kingston Jamaica reggae heritage anchor case", [r"Four Armies|Community Connector", r"Kingston|reggae"]),
])
e(S3, "Four Modes of Passion Travel", r"Four Modes|four modes", [
  ("Mode 1: Practitioner (travels to do the thing)", r"Practitioner mode|Mode 1|The Practitioner"),
  ("Mode 2: Witness (travels for the practice at its peak expression)", r"Witness mode|Mode 2|The Witness"),
  ("Mode 3: Pilgrim (travels to the founding address of the tradition)", r"Pilgrim mode|Mode 3|The Pilgrim"),
  ("Mode 4: Scholar (travels to access primary knowledge)", r"Scholar mode|Mode 4|The Scholar"),
  ("St Andrews anchor: all four modes simultaneously", [r"St Andrews", r"Practitioner", r"Witness", r"Pilgrim", r"Scholar"]),
  ("infrastructure design implications, cross-referenced", [r"(?-i:Practitioner|Witness|Pilgrim|Scholar)s?\b", r"infrastructure"], (321,346)),
  ("authenticity by mode, cross-referenced", [r"Practitioner|Witness|Pilgrim|Scholar", r"authentic", r"Gate"]),
])
e(S3, "Four-Question Tribe Test", r"Four-Question Tribe Test|Tribe Test|four questions", [
  ("Q1: What does the community call itself? Q2: Where does it gather? Q3: How large and committed is the devoted core? Q4: How does it decide where to travel?", [r"Tribe Test|four questions", r"call(s)? itself|gather"]),
  ("applied across all community identification work", [r"Tribe Test", r"identif|screen|apply|applied"]),
  ("PassionExplorer.com applies at scale", [r"Tribe Test", r"PassionExplorer"]),
])
e(S3, "Passion Purpose Index", r"Passion Purpose Index", [
  ("companion measurement framework to the Four-Question Tribe Test", [r"Passion Purpose Index", r"Tribe Test|companion"]),
])
e(S3, "Passion Clusters", r"Passion Cluster", [
  ("1+1=3 economics: network effects when destinations serve same community", r"1\s*\+\s*1\s*=\s*3|network effect"),
  ("dark sky cluster: AlUla, Atacama, Aoraki Mackenzie anchor", [r"AlUla", r"Atacama", r"Aoraki"]),
  ("coffee circuit: Ethiopia and Colombia mini case", [r"Ethiopia|Yirgacheffe", r"Colombia"]),
  ("Mekong MTCO cross-border experience as field reference", [r"Passion Cluster|cluster", r"Mekong"]),
])
e(S3, "Purpose before Passion before Profit", r"Purpose before[- ]Passion|Purpose first|Profit follows passion", [
  ("sequence: Purpose first, passionate community second, profit as outcome", [r"Purpose before[- ]Passion|purpose first|Profit follows passion", r"profit"]),
  ("reversing the order leads to commodification and asset degradation", [r"Purpose before|purpose first|sequence", r"commodif|degrad|revers|wrong"]),
  ("contrasted with: revenue target first, product second, purpose claimed third", r"revenue target|purpose (is )?claimed"),
  ("Bhutan: Gross National Happiness and Sustainable Development Fee, national-scale proof of concept", [r"Bhutan", r"Gross National Happiness|Sustainable Development Fee"]),
])
e(S3, "3S Framework", r"\b3S\b", [
  ("Spirit, Style, Savor: developed with Marcel Stephan, Saudi Tourism Authority", r"Spirit, Style|Savor"),
  ("translates Hafawa into operational principles", [r"\b3S\b", r"Hafawa"]),
])
e(S3, "SOAR Framework (applied to passion tourism)", r"\bSOAR\b", [
  ("Strengths, Opportunities, Aspirations, Results", [r"Strengths", r"Aspirations"]),
  ("developed by Stavros and Hinrichs (2009), adapted by Thraenhart", r"Stavros|Hinrichs"),
  ("inverts SWOT: starts with irreplaceable, not insufficient", r"\bSWOT\b"),
  ("Saudi Arabia Hafawa anchor case", [r"\bSOAR\b", r"Hafawa"]),
])
e(S3, "5Ps Implementation Framework", r"5Ps|Five Ps", [
  ("P1: Pinpoint (identify specific passionate community using Four-Question Tribe Test)", r"Pinpoint"),
  ("P2: Perfect (build product against community’s dependency requirements)", [r"5Ps|Pinpoint|Promote", r"\bPerfect\b"]),
  ("P3: Promote (reach community through peer channels, not paid media)", [r"5Ps|Pinpoint|Perfect", r"\bPromote\b"]),
  ("P4: Prompt (design experiences that convert visitors to advocates)", [r"5Ps|Pinpoint|Perfect", r"\bPrompt\b"]),
  ("P5: Performance (measure retained revenue, repeat rate, referral rate)", [r"5Ps|Pinpoint|Perfect", r"\bPerformance\b"]),
  ("sequence is non-negotiable; skipping Perfect before Promote destroys the result", [r"Perfect", r"Promote", r"sequence|before|skip"]),
  ("published BalancedTourism.com, August 2025", [r"5Ps|Five Ps", r"BalancedTourism"]),
  ("Thailand Passion Ambassador Initiative national-scale anchor case", [r"5Ps", r"Passion Ambassador"]),
])
e(S3, "Three Ambassador Tiers", r"Three Ambassador Tiers|three tiers|Ambassador Tier", [
  ("Tier 1: Peer Recommenders; Tier 2: Community Advocates; Tier 3: Ecosystem Architects", r"Peer Recommender|Ecosystem Architect|Tier 1|Tier 3"),
  ("case against cash payment in every tier", [r"tier|ambassador", r"cash|payment|commission"]),
  ("Hampshire Houghton Club anchor: restricted, elected membership since 1822", [r"Houghton", r"tier|ambassador"]),
])
e(S3, "Transformation Pyramid", r"Transformation Pyramid", [
  ("Level 1: Surface Celebration; Level 2: Cultural Curiosity; Level 3: Passionate Participation; Level 4: Deep Immersion; Level 5: Tradition Keeper", r"Surface Celebration|Cultural Curiosity|Tradition Keeper"),
  ("modeled lifetime value multiplier across levels", [r"Transformation Pyramid|Level", r"lifetime value|multiplier"]),
  ("applied to festival design and progression pathway architecture", [r"Transformation Pyramid", r"festival|pathway|progression"]),
])
e(S3, "4D Model", r"\b4D\b", [
  ("Discover: identify authentic assets and the community they serve", [r"\b4D\b|Develop|Deliver", r"\bDiscover\b"]),
  ("Develop: create experience architecture that converts assets to offerings", [r"\b4D\b|Discover|Deliver", r"\bDevelop\b"]),
  ("Deliver: operate with the consistency the passionate community requires", [r"\b4D\b|Discover|Develop", r"\bDeliver\b"]),
  ("Defend: protect asset and experience from commodification", [r"\b4D\b|Discover|Deliver", r"\bDefend\b"]),
  ("Defend is the phase most destinations never reach", [r"\bDefend\b", r"never reach|most destinations|skip|neglect"]),
  ("Slovenia full 4D progression anchor case", [r"Sloven", r"\b4D\b"]),
])

# ---------------- SECTION 4: KEY CONCEPTS ----------------
e(S4, "Advocate economy", r"advocate economy|ambassador economy", [
  ("devoted visitors as zero-cost distribution channel", [r"advoca|ambassador", r"zero[- ]cost|distribution channel|free"]),
  ("peer recommendation versus paid media comparison", [r"peer", r"paid media|advertising"]),
])
e(S4, "Air Connectivity Paradox", r"Air Connectivity Paradox|air connectivity", [
  ("easy to reach versus worth reaching", r"worth reaching|easy to reach"),
  ("high-volume routes from wrong markets deliver low-yield visitors", [r"route", r"yield|wrong market"]),
])
e(S4, "Ambassador tier", r"ambassador tier", [], see="Three Ambassador Tiers")
e(S4, "Community depth", r"community depth", [
  ("measure of a destination’s resilience through devoted community relationships", [r"community depth", r"resilien|crisis"]),
  ("Community Depth Index for pre-crisis measurement", r"Community Depth Index"),
])
e(S4, "Conservation donor", r"conservation donor|donor", [
  ("passionate visitor who funds conservation beyond the visit fee", [r"donor", r"conservation"]),
  ("Rwanda gorilla trekkers maintaining funding during COVID", [r"Rwanda|gorilla", r"COVID|pandemic", r"donor|donation|fund"]),
])
e(S4, "Conversion rate", r"conversion rate", [
  ("visitors who progress from discovery to advocacy", [r"conversion", r"advoca"]),
  ("passion-aligned promotion versus demographic campaign comparison", [r"conversion", r"demographic"]),
])
e(S4, "Destination dependency", r"destination dependency|dependency", [
  ("the specific reason a passionate community must travel to a particular address", [r"dependency", r"address|must travel|cannot"]),
  ("varies by passion mode: practitioner, witness, pilgrim, scholar", [r"dependency", r"Practitioner|Witness|Pilgrim|Scholar"]),
])
e(S4, "Devoted community", r"devoted communit", [
  ("people organised around a specific passion who make travel decisions based on where that passion is practiced at its highest level", [r"devoted communit|passionate communit", r"highest level|organi[sz]ed around|identity"]),
  ("contrast with demographic segment: passion is identity, not category", [r"devoted|passion", r"demographic", r"identity"]),
], see="passionate community; tribe")
e(S4, "Devotion dividend", r"devotion dividend", [
  ("the economic premium generated when a destination serves a devoted passionate community", [r"devotion dividend", r"premium|yield|more"]),
  ("Devotion Dividend Calculator, stated-assumption model", r"Devotion Dividend Calculator"),
])
e(S4, "Economic leakage", r"leakage", [
  ("revenue lost to OTAs, tour operators, and platform fees before reaching local economy", [r"leakage", r"\bOTA|operator|platform"]),
  ("Bridgetown hotel GM presentation as field illustration", [r"Bridgetown|Barbados", r"general manager|(?-i:\bGM\b)"]),
])
e(S4, "Gross National Happiness (GNH)", r"Gross National Happiness|\bGNH\b", [
  ("Bhutan’s development philosophy prioritizing wellbeing over GDP", [r"Gross National Happiness|\bGNH\b", r"\bGDP\b|wellbeing|well-being"]),
  ("Sustainable Development Fee as GNH operationalized in tourism", r"Sustainable Development Fee|\bSDF\b"),
  ("Happiness Is a Place campaign, High Value Low Impact policy", r"Happiness Is a Place|High Value,? Low Impact"),
])
e(S4, "Irreplaceability", r"irreplaceab", [
  ("the condition that makes a destination non-substitutable for a specific passionate community", [r"irreplaceab", r"substitut|cannot be (replaced|replicated)|anywhere else"]),
  ("three tests for bold positioning (irreplaceability test, exclusion test, purpose test)", r"exclusion test|irreplaceability test|purpose test"),
  ("AI cannot commoditize the irreplaceable physical encounter", [r"irreplaceab", r"(?-i:\bAI\b)|artificial intelligence"]),
])
e(S4, "KPI trap", r"\bKPI", [
  ("when annual review metrics reward arrivals, managers cannot act on retained-value evidence", [r"\bKPI|metric", r"arrivals", r"review|bonus|reward"]),
  ("metric determines what is optimized for", [r"\bKPI|metric|dashboard", r"optimi[sz]|reward|count(s|ed)? the wrong|wrong number"]),
])
e(S4, "Lifetime value", r"lifetime value", [
  ("devoted visitor lifetime value: spending plus repeat visits plus referral recruitment", [r"lifetime value", r"repeat|referr"]),
  ("Transformation Pyramid models multiplier across five levels", [r"lifetime value", r"Transformation Pyramid|Level"]),
])
e(S4, "OTA extraction", r"\bOTAs?\b|online travel agenc", [
  ("15 to 25 per cent commission on accommodation bookings", [r"\bOTAs?\b|online travel agenc", r"commission"]),
  ("at USD 1 billion revenue and 60 per cent OTA penetration: USD 90 million to USD 150 million annual commission", r"USD 1 billion"),
])
e(S4, "Passion cluster", r"passion cluster", [
  ("economic fact about how devoted communities travel across multiple destinations", [r"cluster", r"multiple destinations|across destinations|circuit|several destinations"]),
], see="Passion Clusters")
e(S4, "Passionate community", r"passionate communit", [], see="devoted community; tribe")
e(S4, "Quality signal", r"quality signal", [
  ("the Houghton Club’s restricted membership as quality signal", [r"Houghton", r"restrict|membership"]),
  ("limited access communicates quality more effectively than promotional campaigns", [r"quality signal|scarcity|limited access", r"campaign|promotion|advertis"]),
])
e(S4, "Regenerative tourism", r"regenerat", [
  ("tourism that funds and sustains the assets it depends on", [r"regenerat", r"fund|sustain"]),
  ("Conservation Loop as documented model", [r"regenerat", r"Conservation Loop"]),
])
e(S4, "Restricted membership as a quality signal", r"restricted membership|elected membership|restricted access", [
  ("Houghton Club: restricted, elected membership since 1822", [r"Houghton", r"1822|membership"]),
  ("limited access as strategic positioning, not capacity failure", [r"limited access|scarcity|restrict", r"position"]),
])
e(S4, "Retained revenue", r"retained revenue|retained value|retained yield", [
  ("the fraction of visitor spend that remains in the local economy after OTA and operator extractions", [r"retain", r"\bOTA|leakage|local economy"]),
  ("5Ps Performance metric: measure retained revenue, not arrivals", [r"retained revenue", r"Performance"]),
])
e(S4, "Source market trap", r"source market", [
  ("chasing the nearest large market rather than the right passionate community", [r"source market", r"nearest|largest|wrong|right communit"]),
])
e(S4, "Tribe", r"\btribes?\b", [
  ("Four-Question Tribe Test as identification method", r"Tribe Test"),
  ("distinction from demographic segment: tribe is identity, segment is category", [r"\btribes?\b", r"demographic|segment"]),
], see="devoted community; passionate community")
e(S4, "Volume tourism", r"volume tourism|volume[- ]led|volume model|volume strategy", [
  ("tourism strategy optimized for arrivals count as primary success metric", [r"volume", r"arrivals", r"metric|success|count"]),
  ("structural failure: executing volume tourism well generates the wrong result", [r"volume", r"wrong result|structural|executed well|well executed"]),
  ("compared to passion tourism across economic, political, and environmental dimensions", [r"volume", r"passion tourism", r"political|environmental"]),
])
