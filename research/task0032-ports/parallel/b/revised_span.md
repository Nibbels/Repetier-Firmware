# Fehlender Zuschlag über 20 mm Druckweg

**13 Nettoflanken Unterschied bei 1 mm Filament.** Die zeitliche
Abweichung aus der [aktiven X-Linie](revised_period.md) ist durch
die Menge der noch betroffenen Deposition bestimmt. Bereits eine
einzelne längere Linie kann dadurch deutlich weniger Zuschläge
erhalten. Alle tatsächlich gebuchten Schritte werden bedient.

**Diagnose auf Arduino #3001** für RF2000-X44,
`28e1858993da11ef2d3a5470f8c3ee63fc26de21`. Die CI ist im
Hosttest `task0032-refill-arrival` fehlgeschlagen. Keine Freigabe.

## Geänderte Kontur

Aus X65 Y40 Z2,25 E0 führt G1 nach X85 E1 bei F150. Die
Filamentmenge beträgt 0,05 mm je mm X. Bei beispielsweise 1,75 mm
Filamentdurchmesser entspricht dies einem Querschnitt von etwa
0,1203 mm². Bei nominal 0,25 mm Lagenhöhe wären das rechteckig
gerechnet 0,481 mm Breite. Das ist eine geometrische Plausibilitätsprobe.
Das Verhalten des geschmolzenen Materials wurde nicht gemessen.

Nach dem ersten Aufwärmeintrag wird Z2,50 geplant. Der nächste G1
nach X105 E2 wird entweder nach dem vierten Aufwärmeintrag oder
erst nach Abschluss der X85-Linie geplant. Beide X-Ziele liegen im
gleichen ebenen Tal. Die aktive X85-Linie enthält 3.047 X- und 280
E-Grundschritte. Advance ist mit 20 ms aktiv. Bei einer maximalen
Rate 380 und dem Q16-Faktor 120 bleibt der Vorhalt durchgehend
null, denn 380 × 120 < 65.536.

Die ersten beiden periodischen Termine folgen demselben Zeitansatz
wie die kurze Probe. Am zweiten Termin nach genau einer gemeinsamen
E-Buchung fällt ECMP bei früh geplanter Folgelage auf null.
Spät bleibt der Zuschlag von 419.430 Einheiten zu 2⁻²³ erhalten.

## Exakte Reichweite

U = 8.388.608, R = 419.430. Sei k die Zahl der **positiven
XY-Grundbuchungen**, die spät mit R und früh mit null gewichtet
werden. Sei r der normalisierte früh verbleibende Rest nach allen
gemeinsamen Buchungen einschließlich des Eingangsrests. Bei
unveränderter übriger Gewichtung und ohne Reset des Rests gilt
für die Differenz der ECMP-Buchungen

    Spät − früh = floor((r + k × R) / U)
    Rest spät   = (r + k × R) mod U.

Die Gleichung folgt aus der Summation der
[ganzzahligen Restfortschreibung](https://github.com/Nibbels/Repetier-Firmware/blob/28e1858993da11ef2d3a5470f8c3ee63fc26de21/Repetier/ExtrusionCompensation.h#L35-L46).
Bei wechselndem gleichgerichtetem Faktor ersetzt die Summe der
Differenzen je Buchung das Produkt k × R. Für die beobachtete
Motordifferenz müssen p und h in beiden Läufen gleich sein oder
über Motor + p − h herausgerechnet werden.

Hier gilt k = 279, also k × R / U ≈ 13,9499867 Schritte bzw.
0,0498214 mm Filament vor Rundung. Mit Eingangsrest null ist
r = R. Für einen variablen ganzzahligen Eingangsrest sind es
genau 14 Schritte im Intervall 112 bis 7.969.177 einschließlich,
sonst 13. Die kleine untere Schwelle entsteht, weil
280 × R = 14 × U − 112. Das reine Rechnen mit 5 % würde die
Ganzzahlgrenze falsch setzen.

| Planung | Zuschläge | Netto E | Rest in Q23 | X-Endpunkt |
|---|---:|---:|---:|---:|
| früh | 0 | 280 | 419.430 | 12.952 |
| spät | 13 | 293 | 8.388.496 | 12.952 |

Für die Reichweite zählt die E-Menge bis zum tatsächlichen
Schichtende nach der vorgezogenen Veröffentlichung. Eine feste
Obergrenze in Schritten je Schicht folgt aus dem einzelnen
20-mm-Beispiel nicht. Bei monoton steigenden Schichten wird diese
Ausblendgrenze nur einmal überschritten.

## Nachprüfung und Grenze

[revised_span.py](revised_span.py) als Python-Modul
`parallel.b.revised_span` mit dem passenden Quellbaum und dem
[geprüften Arduino-Archiv](revised.py). Die Projektion übernimmt
die vorbereitete Vorgeschichte, den Timer1-Vorlauf, 125 echte
COMPB-Aufrufe und die periodischen Besuche bis vor den zweiten
produktiven X-Aufruf. Die G1-Dispatcher einschließlich Processing
kosten für Z 19.437 und für die folgende X-Linie 22.206 CPU-Takte.
Die frühe Planung passt unter den angesetzten Lasten in das
geprüfte Vorlauffenster.

Ab X-Schritt zwei führt der Test jeden weiteren Queue-Aufruf und
den zugehörigen E-Dienst getrennt aus. Die Neuberechnung wird in
der Mitte und am Ende wiederholt. Bei festem Schichtpaar, gleicher
Z-Position und konstanter Mesh-Tiefe ändert sie den jeweiligen
Faktor nicht. Die E-Bilanz und der Q23-Rest stimmen nach jedem
der 3.047 X-Schritte. Kein erneuter Nachschub bis zum Vergleich
der Endstände, keine Störung. Dies ist ein funktionaler Lauf mit
begrenztem Zeitausschnitt. Eine komplette Zeitachse mit Host,
Temperaturregelung und verschachtelten Interrupts bleibt offen.

## Der Unterschied bleibt bis M400 erhalten

[span_end.py](span_end.py) setzt die beiden Durchläufe **ohne
Zustandswechsel von außen** ab dem oben gemessenen Ende der ersten
X-Linie fort. Beide Planungen enthalten jetzt dieselben zwei
Aufträge. Die Berechnung bei bestätigter Folgelage wird vor dem
Z-Hub, nach jeweils 160 Flanken und am Linienende wiederholt.
Bei ausgeführtem Z von 2.880 bis 3.200 Schritten bleibt der
Zuschlag null. Ziel und angewandte Z-Korrektur sind ebenfalls
null. Der Q23-Rest vom Ende der ersten Linie bleibt unverändert.

Die echte Z-Fahrt erzeugt **320 positive Z-Flanken**. Für X85
nach X105 bei E1 nach E2 kommen in beiden Fällen genau 3.048
positive X-Flanken und 280 positive E-Flanken hinzu. Der Prüfer
zählt an den Pins mit Vorzeichen und prüft nach jedem Slot des
Fortsetzungsstücks die Summe aus Motor, offenem Anteil und
abgezogenem Vorhalt. Kein zusätzlicher Richtungswechsel,
keine negative Korrektur. Das abschließende M400 läuft durch den
Wartezweig, gefolgt von 70 Timer1-Leeraufrufen.

| Zeitpunkt der Folgeplanung | XYZ nach M400 in Schritten | E netto | p | h | ECMP-Rest |
|---|---|---:|---:|---:|---:|
| früh | 16.000, 6.095, 3.200 | 560 | 0 | 0 | 419.430 |
| spät | 16.000, 6.095, 3.200 | 573 | 0 | 0 | 8.388.496 |

Die Differenz von 13 Schritten entspricht 0,04643 mm Filament
nach Schrittquantisierung. Es bleibt kein Motorauftrag, der bei
längerem Warten die Differenz ausgleichen könnte. Bei der späteren
Gewichtung weiterer Buchungen ist der Rest weiter mitzuzählen.

Beide Verläufe auf beiden Originalbildern von [1f6acee1](deposition.md)
mit `parallel.b.span_end` und den dortigen Eingaben. #3002 mit
fehlgeschlagenem Z-Kettentest, #1438 erfolgreich. Ab dem Ende der
ersten Linie werden Timer1 und COMPA vollständig, aber seriell
aufgerufen. Die Prüfgrenze für die Zeitachse oben bleibt bestehen.
