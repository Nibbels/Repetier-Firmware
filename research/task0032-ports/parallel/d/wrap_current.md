# Timer0 und Heizüberwachung auf 1f6acee1

**Beim RF2000-X44 vergehen bei regulären Timer1-Eintritten vom
sichtbaren, freigegebenen COMPA-Flag bis zur Auswahl höchstens 3.963 Takte. Für die Quittung des Timer0-Überlaufs
genügen 14.473 Takte, bei festem I = 36 ohne kurzen Altbestand 10.076.**
Alle Zeiten sind obere Grenzen in CPU-Takten unter den folgenden
Bedingungen. Der Prüfer benutzt die [Originalarchive](current.py) Arduino
#3002 und Native #1438 auf `1f6acee1620b7bbcfa29eea233b76f39011e60a2`.
Der spätere Linked-Schritt von #3002 scheiterte. Die verknüpften
X44-Programme und die vorliegenden Berichte dienen zur Diagnose.

## Geltungsbereich

Die [Annahmen zur Interruptzulassung](../../solo_timer_carry.md)
gelten bis zur jeweiligen Frist. Erforderlich sind gültige Register-,
Objekt- und Stackzugriffe, Timer0 normal /64, das reguläre B-Raster
ab OCR0B = 64 und laufende Uhren. Es gelten nur die sieben geprüften
Vektoren. Nur Timer1 öffnet für andere Interrupts und sperrt dabei
sich selbst. Jeder neue Timer1 erreicht die erste SEI-Folge. Frühe Rückkehr
wegen einer mechanischen oder terminalen Sperre, Abschalten und Reset
sind ausgeschlossen.
Bei einem Schnitt mitten im Druck ist eine gültige Vorgeschichte
erforderlich. Die Rechnung deckt eine erste E-Freigabe, eine laufende
Z-Korrektur und einen bereits begonnenen RX- oder TX-Dienst ab.
Verlustfreiheit des UART und Erreichbarkeit eines bestimmten Druckverlaufs
bleiben offen.

Der [Prüfer](wrap_current.py) vergleicht die geladenen ELF-Abschnitte.
Er löst die Verweise auf den Konstruktor und 269 Einträge in 13
Sprungtabellen mit Ziel und Anzahl der Sprünge auf. Die 177 JMP-Stubs
decken genau diese Zielmenge ab. Die Vektoren und alle übrigen
Programm- und Initialisierungsbytes stimmen überein. Auf Arduino
berechnet er die sieben Vektorgraphen und die Vordergrundmasken neu.
Für die alten Registerprüfungen erhalten die versetzten Stellen ihre
bisherigen Namen. Die Zeitrechnung verwendet die aktuellen Adressen,
insbesondere `0x2ee0c` für die E-Freigabe.

## Warum der Archivbericht drei Takte weniger ergibt

Bei durchgehend gesetztem OCIE0A und anstehendem OCF0A bis zur Auswahl
ist die teuerste der acht Rückkehrlagen `afterLowerThenReturn`.
Ein laufender niedriger priorisierter Dienst braucht noch höchstens
1.567, der unterbrochene Timer1 bis RETI 982 und der nächste reguläre
Timer1 bis zur Öffnung 402. Die Rechnung lässt zehn Takte je Eintritt
einschließlich Vektorsprung zu.

| Ansatz | Vordergrund | Zwei Fortsetzungen | Auswahl | Mit 262 Dienst und 9 Freigabe |
|---|---:|---:|---:|---:|
| #3002 advance-service.json | 999 | 10 | 3.960 | 4.231 |
| Mit EEPROM | 1.000 | 12 | **3.963** | **4.234** |

Für jeden Besuch einer der fünf EECR-Schreibstellen kommen vier
Takte hinzu. Der längste geschlossene Abschnitt hat 994 Takte,
der angeschnittene Befehl bis sechs. Bei zusätzlich gesichertem
PWM-Phasenausschluss sind 3.798 bis Auswahl ausreichend. Für
[die Intervallrechnung](../../advance/interval.md) bleibt R = 4.234
zulässig. Das bestätigt nur den Dienstpreis. Buchungsdichte, Rückstände
und die Wirksamkeit einer konkreten E-Anforderung sind separat zu prüfen.

## COMPB und Überlauf

Die vier Kurven stammen aus 107.545 Vordergrund- und 38.223 Timer1-Zuständen.
Bis zu 23 offenen Befehlen passen höchstens zwei zusätzliche E-Freigaben
in den Vordergrund oder einen beliebigen Timer1-Abschnitt und je eine
in Präfix und Rückweg. Der Prüfer berechnet für jeden Besuch der
Freigabe zusätzlich 262 Takte. Für autonome COMPA genügen 236.
Die erste Abtastung liegt frühestens 101 Takte nach Beginn des Rumpfs.

Die [Rechnung mit geteilten Wartezeiten](../../solo_timer_chunks.md)
erlaubt wirksame E-Intervalle ab 30 Timer0-Ticks und rechtmäßig entstandene
kurze Schlussstücke. Verwendet wird hier der Zweig mit regulären
Timer1-Aufrufen. Die neue Fragmentkurve ergibt bei drei offenen Befehlen
1.785. Somit gilt 2 × 236 + 1.785 < 230 + 2.086 für den Ausschluss
einer dritten autonomen Auswahl im alten Endstück ohne B. Für zwei
aufeinanderfolgende B genügen 1.402 + 690 Takte. Der ADC-Zähler
kann nach seiner Rücksetzung in diesem Paar nicht erneut 32 erreichen.
Ein Heizrahmen und ein Tastenscan schließen sich aus.

| Intervall | OCR0B direkt | OCR0B mit Vorgänger | Überlauf bis Quittung |
|---|---:|---:|---:|
| ab 30 mit Schlussstück | 3.946 | 3.817 | 14.473 |
| 36 ohne kurzen Rest | 3.708 | 2.819 | 10.076 |
| Strikte Frist | 4.032 | 4.032 | 16.384 |

Bei I = 36 hat ein beim Umschlag noch laufender B wenigstens
4.032 − (3.708 − 112) = 436 Takte absolviert. Mit dem
[gemeinsamen Budget für alte und neue Timer1-Abschnitte](wrap.md)
schließt sich das Fenster vor dem vierten neuen B-Flag. Nur wenn
für alle betroffenen B zusätzlich die warmen Preise 850 und 467
gelten, reichen 7.982 Takte vor dem dritten Flag. Diese niedrigeren
Preise sind hier Voraussetzungen.

## ADC und Ausgänge

Die [Stempel- und Rahmenrechnung](wrap.md) verwendet die breitere
reguläre Grenze. Ab sichtbarem B-Flag genügen 3.834 bis Auswahl und
5.236 bis RETI. Ein warmer Wandler mit höchstens 14 × 128 Takten ist
spätestens beim übernächsten B fertig. Für die jüngste abgeschlossene
Charge bleiben bei drei Kanälen und Stempel zu Chargenbeginn höchstens
1.053.812 Takte Alter. Bis zur Altersprüfung bleiben 546.188 Takte.
Das garantiert weder die Reservierung noch ein rechtzeitiges Abholen.

Ab Vergleichsgleichheit ergeben sich unter den zusätzlichen Bedingungen
aus [der Abschaltrechnung](wrap.md) folgende Grenzen für die Software.

* Timer3 muss sichtbar und freigegeben bleiben. Mit 95 Takten ab
  B-Auswahl bis zum Löschen beider Ausgänge ergeben sich
  256 + 4.096 + 3.834 + 95 = **8.281**.
* Bei dauerhaft gesperrtem Fortschritt, aktiver Überwachung und gerader
  Heizphase genügen bei Timer5 bis zum Abschalten
  256 + 128 × 4.096 + 3.834 + 1.321 = **529.699**.
* Bei regulärer WDI-Umschaltung und gültigem Fortschritt genügen 517.236
  zwischen fallenden Flanken. Zwischen Temperaturtick-Veröffentlichungen
  genügen 1.606.772. Der Aufruf der Temperaturregelung bleibt offen.

A73 führt 22.350 als bedingte Abschaltgrenze und 719 < 1.024 als
Fortschrittsdiagnose. **Sieben P0-Prüfungen bleiben offen**, darunter
Bild- und MMIO-Zuordnung, Stack, Abschaltdominanz, Fortschrittsfreigabe
und zusammengesetzte Abschaltreaktion. Keiner dieser Werte ist eine
P0- oder Hardwarefreigabe. Die frühere Ausweitung auf mechanische
Sperren ist hier nicht erneut nachgewiesen.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions, Python ab 3.11
und NetworkX 3.4.2. SOURCE bezeichnet den Checkout von 1f6acee1.

```sh
python3 -B -m parallel.d.wrap_current "$SOURCE" 3002.zip 1438.zip
python3 -B -m unittest parallel.d.wrap_current_test
```

Der Kurvenabdruck umfasst Vordergrund, Fragment, Präfix und Endstück
in dieser Reihenfolge. SHA-256 der JSON-Darstellung ist
`803c41e0fccc9293ac126b711ae44ae44829ff278db225fb90c127684646ae40`.
SHA-256 der sortierten Ergebniszeile mit LF
`b3191bb37806f04bebb7f61b5e5cc7642a07a8d1c7ae17ef1b1fcaecd7250ef9`.
