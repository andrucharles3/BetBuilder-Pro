# Sports Builder Pro – Match Intelligence v2

## Hvad systemet gør
- Vælg dagens eller kommende fodboldkampe.
- Filtrér på turnering og søg efter hold.
- Vælg én eller flere kampe og åbn kampanalyse.
- Se 1X2-modelchance, målfordeling, historiske hjørnespark- og kortfrekvenser, når data findes.
- Data opdateres automatisk hver sjette time via GitHub Actions.

## Gratis datakilde i denne version
Open Matchday GitHub-datasæt bruges til resultater, fixtures og de statistikfelter, som findes i filerne. Den aktuelle opsætning omfatter Et bredt katalog med omkring 75 ligaer og pokalturneringer, bl.a. Danish Superliga, Premier League, 2. Bundesliga, Championship, Eredivisie, Primeira Liga, MLS samt Champions/Europa/Conference League. Dækningen varierer pr. turnering og kamp.

## Vigtigt om sandsynligheder
- 1X2 og mål beregnes med en foreløbig Poisson-model ud fra seneste afsluttede kampe og hjemmebanefaktor.
- Hjørne- og kortmarkeder beregnes som empiriske frekvenser på de registrerede kampe, ikke som fuldt kalibrerede fremtidsprognoser.
- Spillermarkeder er ikke tilgængelige i denne build, fordi datakilden ikke leverer komplet verificeret spillerstatistik pr. kamp.
- Manglende statistik vises som utilgængelig, aldrig som 0.
- Procenter er estimater, ikke garantier eller investeringsråd. Modellen kræver backtesting og kalibrering før den bør bruges til beslutninger.

## Installation
1. Upload indholdet af mappen til roden af dit GitHub-repository på `main`.
2. Sørg for at inkludere den skjulte `.github`-mappe.
3. Åbn GitHub Actions og kør `Sports Builder Pro Match Data Refresh`.
4. Vent på at data-validering og commit gennemføres.
5. Åbn GitHub Pages og genindlæs.

## Privat brug
Ingen bookmakerintegration, ingen Betano-statistikker og ingen obligatoriske API-nøgler.


Bemærk: Turneringer vises i filteret ud fra kataloget, også når der endnu ikke er kommende kampe tilgængelige i datafeedet. En valgt liga uden tilgængelige kampe viser derfor en tom kampoversigt. Kildens registrerede dækning varierer; nogle konkurrencer har kun begrænset kalender-/rundeplan.
