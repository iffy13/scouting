# Manual corrections after reading every sub-entry reference in context (29 Nov 2026).
# SET: replace the page list entirely -> [(page label, anchor regex)]
# DROP: remove these page labels
# RENAME: sub-entry wording changes
RENAME = {
 ("Indonesia","Marcus, photography advocate, 47 bookings, zero formal arrangement"):
   "Indonesian photography specialist, peer advocate with no formal arrangement",
}
SET = {
 ("Barbados","rum heritage programme, OTA leakage analysis"): [("26","rum heritage"),("30","rum heritage")],
 ("Barbados","rum masters, USD 800 per workshop day"): [("30","USD 800")],
 ("Barbados","inter-ministerial coalition, stakeholder alignment"): [("32","Inter-Ministerial"),("353","inter-ministerial"),("357","inter-ministerial")],
 ("Indonesia","Indonesian photography specialist, peer advocate with no formal arrangement"): [("372","photography specialist"),("373","Indonesian photography")],
 ("Hampshire, England","Houghton Club, restricted membership since 1822"): [("xxxiii","Houghton Club"),("306","Houghton Club"),("323","Houghton Club"),("339","Houghton Club"),("381","Houghton Fishing Club")],
 ("Santorini, Greece","cruise ship economics: gross revenue versus net loss calculation"): [("26","cruise passenger")],
 ("Slovenia","strategic air connectivity, city pairs for outdoor enthusiasts"): [("73","AIR CONNECTIVITY")],
 ("Rum and spirits heritage","Barbados: rum masters, USD 800 per workshop day"): [("30","USD 800")],
 ("Rum and spirits heritage","OTA extraction illustrated through rum tourism economics"): [("26","rum heritage"),("30","rum heritage")],
 ("Air Connectivity Paradox","high-volume routes from wrong markets deliver low-yield visitors"): [("72","Airline Route"),("73","volume routes")],
 ("Advocate economy","devoted visitors as zero-cost distribution channel"): [("93","peer advocacy")],
 ("Tribe","distinction from demographic segment: tribe is identity, segment is category"): [("4","Passion isn"),("223","That is a tribe"),("393","Passion Tribes")],
 ("Quality signal","limited access communicates quality more effectively than promotional campaigns"): [("334","tightly limited"),("339","quality signal")],
}
DROP = {
 ("Mongolia","purpose-before-passion pivot, GIZ workshop Ulaanbaatar 2019"): {"xlvii","71"},
 ("Mongolia","dark sky and nomadic wisdom positioning"): {"74"},
 ("Eagle hunting and falconry","Mongolia dark sky and nomadic wisdom (same geography)"): {"74"},
 ("Astronomy and dark sky tourism","astrophotographer community, IDA certification system"): {"204"},
 ("Apitourism and beekeeping heritage","4D Model full progression, Slovenia anchor"): {"242"},
 ("Five-Gate Authenticity Filter","applied before product launch, not after negative reviews"): {"5","14","138"},
 ("Jazz and blues heritage","New Orleans: Jazz Fest, Frenchmen Street, Witness mode"): {"29"},
 ("Rum and spirits heritage","rum heritage strategy, inter-ministerial coalition"): {"351"},
 ("Surfing heritage","coastal development restrictions to protect asset"): {"115"},
 ("Three Ambassador Tiers","case against cash payment in every tier"): {"265"},
 ("Passion Clusters","1+1=3 economics: network effects when destinations serve same community"): {"81"},
 ("Passion Clusters","Mekong MTCO cross-border experience as field reference"): {"64"},
 ("Purpose before Passion before Profit","reversing the order leads to commodification and asset degradation"): {"196","209","299","314"},
 ("Transformation Pyramid","modeled lifetime value multiplier across levels"): {"xxxvii","138","225"},
 ("5Ps Implementation Framework","published BalancedTourism.com, August 2025"): {"xlvi","314"},
 ("Four Modes of Passion Travel","Mode 1: Practitioner (travels to do the thing)"): {"86","89","94"},
 ("Advocate economy","peer recommendation versus paid media comparison"): {"86","516"},
 ("Conversion rate","visitors who progress from discovery to advocacy"): {"82","143","453"},
 ("Destination dependency","the specific reason a passionate community must travel to a particular address"): {"197","526"},
 ("Devoted community","people organised around a specific passion who make travel decisions based on where that passion is practiced at its highest level"): {"5","49","196","232"},
 ("Devoted community","contrast with demographic segment: passion is identity, not category"): {"10"},
 ("Devotion dividend","the economic premium generated when a destination serves a devoted passionate community"): {"505"},
 ("KPI trap","metric determines what is optimized for"): {"56","384"},
 ("Lifetime value","Transformation Pyramid models multiplier across five levels"): {"225"},
 ("Quality signal","limited access communicates quality more effectively than promotional campaigns"): set(),
 ("Restricted membership as a quality signal","limited access as strategic positioning, not capacity failure"): {"72"},
 ("Regenerative tourism","tourism that funds and sustains the assets it depends on"): {"473"},
 ("Volume tourism","tourism strategy optimized for arrivals count as primary success metric"): {"73","244"},
 ("Community Depth Index","four dimensions: repeat and referral rates, revenue concentration, community-asset connection, crisis communication capacity"): {"283"},
 ("Discovery to Advocacy Arc","applied to ambassador economy"): {"xvi"},
}
# keep only pages whose text matches (for subs where wording must be present)
REQUIRE = {
 ("Rwanda","community revenue sharing"): r"revenue[- ]sharing|Revenue sharing",
 ("Rwanda","conservation funding in the hundreds of millions of dollars since the mid-2000s"): r"hundreds of millions",
}
# main-entry page lists set explicitly (term is on nearly every page; index the defining passages)
MAINSET = {
 "Passionate community": [("xxxii","devoted passionate community"),("154","passionate community"),("223","passionate community"),("232","passionate community"),("300","passionate community")],
 "Devoted community": [("xxxii","devoted passionate community"),("257","devoted communities"),("269","devoted communities")],
}
