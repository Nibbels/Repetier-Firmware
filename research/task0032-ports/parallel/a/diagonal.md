# 0044 · X44-Diagonale mit 20 vorgelegten Befehlen

Die [native CI-Diagonale](consumers.md) verwendet RF1000. Der Zusatztest
[diagonal.py](diagonal.py) führt die Diagonale erstmals in dieser Prüfung
auf den X44-Programmen von Arduino #3000 und Native #1436 aus. Beide
Bauwege stammen aus `c48c392c`. Der Prüfer übernimmt den vorhandenen
[V2-Ablauf](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/tools/task0044/task0044-timed-admission.py)
und den [Beobachter der E-Buchungen](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/tools/task0044/task0044-advance-attribution.py).
Im Timer-Modell ersetzt er die RF1000- durch eine X44-Prüfung und
nimmt PL3 aus der Richtungsmaske. Der Z-Schritt liegt auf PF3.
Die Firmware bleibt unverändert.

Der vorbereitete Zustand setzt referenzierte Achsen, ebenes Bett,
ruhende Motoren mit Freigabe und eine leere E-Bilanz voraus. Takt null
liegt nach der Initialisierung vor der ersten Aufnahme. Die Uhr läuft
mit 16 MHz, Timer1 beginnt nach Aufnahme des 20. Befehls. Ein G1
verlangt jeweils 0,05 mm bei 45° und 60 mm/s sowie 0,002 mm Filament.
Das sind die Vergleichswerte des bisherigen Tests mit 152,38 Schritten/mm
auf XY und **256 Schritten/mm auf E**. Der Werkswert für E beim RF2000
wäre 280. Die Druckerverbindung, Heizungen, ADC/PWM und DMS sind
ausgenommen. Vollständige geprüfte V2-Rahmen werden am RX-Ring
bereitgestellt, die Quittungen am TX-Ring geprüft und entnommen.

Bei jedem Lauf stimmen der vollständige Bericht, alle vorbereiteten und
ausgeführten G1 sowie sämtliche E-Buchungen und Pulse in beiden Bauwegen
überein. Kein Lauf unterbricht die Fahrt wegen einer leeren Warteschlange.
Am Ende sind Vorhalt und offener Saldo jeweils null.

| G1 | Advance (ms) | Takte bis Ende | X und Y je | E vor | E zurück | E netto | Max. Betrag des offenen Saldos |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 35 | 30 | 4 815 057 | 189 | 22 | 4 | 18 | 2 |
| 1000 | 0 | 50 067 107 | 5387 | 512 | 0 | 512 | 1 |
| 1000 | 20 | 57 025 169 | 5387 | 515 | 3 | 512 | 3 |
| 1000 | 30 | 56 913 873 | 5387 | 529 | 17 | 512 | 3 |

Die 17 Rückpulse des bisherigen RF1000-Vergleichs treten damit auch
beim Solo-Programm unter denselben Testwerten auf. Fünf stammen aus
G1 1000. Je zwei stammen aus den Paaren 86/87, 502/503, 543/544,
711/712, 752/753 und 961/962. In G1 86 fällt der Vorhalt von sechs
auf fünf. Der Saldo −1 bleibt stehen, bis der Vorhalt in G1 87 auf
vier fällt. Beide Rückpulse erfolgen in G1 87 noch vor dessen
Grundbuchung. Bei L20 gehen alle drei Rückpulse auf G1 1000 zurück.

Die Projektion für geradlinige Einzelachsen in
[MotionPlanner.cpp](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/MotionPlanner.cpp)
greift auf der Diagonalen nicht. Je nach Rundung hat das Segment fünf
oder sechs primäre Schritte. Der Q16-Faktor beträgt bei L30 jeweils
201 bzw. 167, bei L20 jeweils 134 bzw. 111. Eine negative Buchung des Vorhalts allein erzwingt
keinen Rückpuls. Beim kurzen L30-Lauf sinkt der Vorhalt in G1 35
zunächst von fünf auf vier. Die neue Grundbuchung gleicht den offenen
Schritt aus. Zwei weitere Rücknahmen ergeben −2, worauf zwei Rückpulse
folgen. Die Freigabe des Restvorhalts bei Stillstand ergibt die letzten
beiden. Alle vier gehen auf das letzte Segment zurück.

Der Prüfer vergleicht X und die E-Grundbuchung nach jedem G1 mit
unabhängiger ganzzahliger Rundung des absoluten Sollwerts. Er prüft
Y am Ende sowie nach jeder E-Buchung und jedem Puls die Bilanz
`Grundsumme + Vorhalt = ausgegebene Schritte + offener Saldo`.
Als Gegenproben verschiebt er eine Grundbuchung von G1 1 zu G1 2
und verändert separat einen Vorhalt. In beiden Fällen bleibt die
Endsumme gleich. Beide Änderungen müssen auffallen.

Zur Wiederholung Python 3.12 mit aktiven Assertions verwenden.
Argumente wie bei [consumers.py](consumers.py), danach die
Advance-Zeit in Millisekunden und die Anzahl G1 der jeweiligen Zeile.
Kein Nachweis von Ankunftszeiten ab Boot, Materialverhalten oder einer
allgemeinen Obergrenze.

## Wiederholung auf f37aed6b

Je 1.000 G1 auf [Arduino #3006 und Native #1442](reloc_native_pair.md).
Gleicher vorbereiteter Beginn wie oben. Für beide Bauwege stimmen
die Zeitpunkte, vorzeichenbehafteten Buchungen und Pulsfolgen des
[Vergleichs](diagonal.py) überein. Je 5.387 X- und Y-Schritte.

| Advance in ms | CPU-Takte | E vor | E zurück | E netto | Maximaler Betrag im Saldo |
|---:|---:|---:|---:|---:|---:|
| 0 | 49.970.791 | 512 | 0 | 512 | 1 |
| 20 | 57.027.985 | 515 | 3 | 512 | 3 |
| 30 | 56.916.945 | 529 | 17 | 512 | 3 |

Auch die Nummern der G1, denen die Rücknahmen zugeordnet sind,
stimmen mit dem älteren Befund überein. Diese Rücknahmen des
Vorhalts gehören zur Advance-Regelung. Die [reinen E-Befehle](verify-crossing.md#reine-e-befehle-und-druckbahn-auf-f37aed6b)
beim Versetzen haben einen eigenen Test.

Für jede Zeile `diagonal.py` mit Checkout f37aed6b, ZIP #3006,
ZIP #1442, Advance in ms und 1000 aufrufen. Dahinter vollständige
Commit-ID, SHA-256 des Arduino-ZIP und SHA-256 des nativen ZIP angeben.
