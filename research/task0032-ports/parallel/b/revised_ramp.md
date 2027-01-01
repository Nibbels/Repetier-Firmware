# Wiederholte dichte Mischfahrt mit begrenzter Beschleunigung

**Auch beim wiederholten dichten Schluss ist der Rückzug vor der
nächsten stationären E-Buchung entleert**, wenn die unten angegebenen
Energiegrenzen und die gemeinsamen Dienstbedingungen gelten. Das
schließt die Lücke der [Rechnung allein mit vMax](revised_credit.md).
Stand `28e18589`, RF2000-X44. **Diagnose der fehlgeschlagenen Läufe
#3001 und #1437.** Die bedingte Rechnung ersetzt keine grüne CI.

## Welche Raten sind erreichbar?

Es gelten die [beiden quantisierten Folgen](revised_mix.md) mit
Advance und ECMP bis 419.431 / 2²³ bei positiver XY-Deposition.
Zusätzlich verlangt der [Prüfer](revised_ramp.py) die vorbereiteten
Beschleunigungen, reguläre Queue-Rampen und intakte Zeitanker.
Die Übergabe X → Y der letzten beiden Linien hat auf beiden Seiten
höchstens 987² Energie. Alle übrigen Übergaben stehen. Wiederholung
bedeutet gleichartige vollständige Blöcke mit denselben Grenzen,
ohne Grid-Übergabe, Fortsetzungsflag oder Eingriff. Es gibt keine
Annahme über den Abstand empfangener Pakete.

Für N Primärschritte und Beschleunigung a kann die Energie pro
Schritt höchstens um 2a zunehmen. Sie muss am anderen Ende mit
höchstens derselben Änderung wieder die reservierte Grenze erreichen.
Mit den Grenzen u² am Eintritt und v² am Austritt ist die Rate nach
j Schritten daher höchstens die ganzzahlige Wurzel aus

    min(vMax², u² + 2aj, v² + 2a(N−j)).

Für beide Blöcke sind die sieben Höchstraten so auf 2.071, 3.638,
4.480, 2.947, 6.734, 4.222 und 4.222 begrenzt. Zwischen zwei
E-Buchungen zählt für h das Maximum über alle berührten Grenzen,
jeweils Rate × Q16-Faktor / 65.536 aufgerundet. Das umfasst den alten
Vorhalt vor dem Store und den möglichen Aufschlag beim Absenken.
Damit bleiben höchstens 20 bzw. 78 Vorhaltschritte.

Aus zwei benachbarten Obergrenzen r, r' folgen mindestens
⌈32.000.000 / (r+r')⌉ Takte pro Primärintervall. Bei zwei tatsächlich
verschwindenden Raten ist auch der Nenner der Ruheformel höchstens
r+r'. Der Prüfer zählt davon höchstens 7.726 je Abstand, denselben
Höchstwert wie in der gröberen Rechnung. Für einen Slot mit Index b
ab null liegt der Anker hinter der Buchung. Vom Anker a bis b zählen
die Intervalle a+1 bis b mit Index ab null. Für ein ganzes
Buchungsfenster werden **einmal 7.726** abgezogen, damit der letzte
noch unvollständige Abstand sicher unberücksichtigt bleibt. Am
Linienende zählt das Suffix nur bis zum letzten Anker. Der erste
Abstand der Folgelinie und reine Leerfahrten bringen hier keine Zeit.

## Ergebnis für I = 36 bis 40

Bei höchstens 3.963 Takten bis zur COMPA-Auswahl und den übrigen
[Dienstbedingungen](revised_credit.md) gelten für q = p − h folgende
Grenzen einschließlich periodischer Wiederholung.

| Profil | q insgesamt | q nach letztem produktiven Timer1 | Ab ununterbrochenem drain bis letzter Puls |
|---|---:|---:|---:|
| Sieben | −44 bis +47 | −10 bis +2 | 80.828 Takte |
| Dichter Schluss | −78 bis +74 | −29 bis +71 | 503.070 Takte |

Vor dem Rückzug gilt q ≤ 3, nach der letzten negativen Buchung
q ≥ −44. Mindestens 70 − 3 − 44 = 23 Rückpulse sind bereits erfolgt.
Bei passender DIR ist auch die leere Folgebedienung spätestens nach
12.663 + 44 × 6.922 = 317.231 Takten beendet. Vor dem Wiedervorschub
bleiben mindestens 430.162 − 317.231 = **112.931 Takte Reserve**.
Nach dessen letzter Buchung bleiben höchstens 46 offen, vor dem
folgenden ersten X höchstens 41.

Für D wurde außerdem nur die Grenze zur Auswahl geändert und das
gesamte Fenster neu gerechnet. Bei 5.336 Takten stehen vor dem Rückzug
höchstens 4 bzw. 14 und danach höchstens 50 in Gegenrichtung offen.
Damit sind auch im dichten Fall mindestens sechs Rückpulse erfolgt.
Mit F = 23.704 und B = 8.295 endet die letzte leere COMPA spätestens
bei F + 49 B = 430.159. Bei 5.337 erhöht sich diese Schranke auf
430.211 und reicht nicht mehr. Die Zahl 5.336 gilt nur für die hier
untersuchte Trennung. Sie gibt keine gemessene IRQ-Latenz an.

## Nachprüfung

Ab `research/task0032-ports` unter Python 3.12 mit aktiven Assertions
das Modul `parallel.b.revised_ramp` ausführen. Für I = 40 werden alle
Fenster über drei Perioden gegen die lineare Rechnung geprüft. Zwei
optionale Argumente sind die umgeleiteten Ausgaben von
`parallel.b.revised_mix` für den Grundblock und mit `dense`. Alle
18 vorliegenden Ausführungen stimmen bei den 14 Grenzstellen je
Profil mit den Rest- und Bilanzbedingungen überein. Für die
Advance-Profile werden zusätzlich die Salden mit den Grenzen verglichen.
