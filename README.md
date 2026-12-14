# Sports Builder Pro – Balanced Edition

## Formål
Personligt, privat fodboldanalyse- og kuponværktøj. Systemet finder statistisk underbyggede enkeltmarkeder og kan sammensætte dem mod en samlet odds-målsætning omkring 8–10.

## Strategi
- Balanceret profil: historisk hit rate, stikprøvestørrelse og datakvalitet vurderes sammen.
- Ingen automatisk bookmakerforbindelse.
- Ingen Betano- eller Bet365-statistikker.
- Brugeren indtaster selv decimalodds i markedsscanneren.
- Kuponmotoren bruger højst ét ben pr. kamp som standard for at reducere korrelation.
- Systemet afviser kuponer, hvis der ikke findes nok stærke ben med indtastede odds til at nå målodds.

## Data
Workflowet henter åbne kampdata fra Open Matchday for:
- Premier League
- La Liga
- Bundesliga
- Serie A
- Ligue 1
- Champions League

Der hentes op til 180 dages historik og 14 dages kommende kampe. Statistikfelter som hjørnespark og kort vises kun, når kilden har leveret faktiske værdier. Manglende data bliver ikke fortolket som nul.

Kildens dækning varierer mellem turneringer og kampe. Systemet kan derfor vise målmarkeder uden at kunne vise hjørne- eller kortmarkeder for samme kamp. Det er forventet og skal fremgå af analysen.

## Installation
1. Upload hele projektets indhold til roden af dit GitHub Pages-repository.
2. Commit til `main`.
3. Åbn Actions og kør `Sports Builder Pro Data Refresh`.
4. Vent på at data-validering og commit gennemføres.
5. Åbn GitHub Pages og genindlæs siden.

## Brug
1. Vælg kampperiode og målodds.
2. Tryk `Analysér kampe og find stærke ben`.
3. Indtast selv decimalodds i markedsscanneren.
4. Tryk `Byg kupon`.
5. Åbn `Analyse` på et ben for at se historik, hit rate, stikprøve og forklaring.

## Modelbegrænsninger
- Historiske hit rates er deskriptive og ikke garanti for fremtidige udfald.
- Sandsynlighederne udjævnes mod 50 % for at dæmpe små stikprøver; de er ikke kalibreret før backtesting.
- Samlet kuponsandsynlighed er et forenklet estimat. Ben kan være korrelerede, også på tværs af kampe.
- Ingen forventet værdi kan beregnes uden aktuelle odds og valideret sandsynlighedsmodel.
- Open Matchday er en gratis tredjepartskilde; dækning, opdateringsfrekvens og vilkår kan ændres. Bevar attribution til upstream-kilden.
