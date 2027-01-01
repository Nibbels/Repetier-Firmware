# Timer0 im laufenden X44-Druck auf f37aed6b

**Bei autonomen E-Intervallen und positiven Resten ab 16 Ticks
reichen 14.962 CPU-Takte bis zur Überlaufquittung.** Die Reserve
beträgt 1.422 Takte bei 16 MHz. Für das Schreiben von OCR0B bleiben
im ungünstigeren der beiden Fälle 86 Takte. Das setzt den unten
genannten Timer3-Vorlauf voraus.

RF2000-X44 Solo, [Arduino #3006 und Native #1442](x_pair.md#abschluss-auf-f37aed6b).
A hat [ab 16 mit gröberen Aufrufpreisen gerechnet](https://github.com/Nibbels/Repetier-Firmware/blob/fd2a440b35046fb747cb38e318a848c4638519a1/research/task0032-ports/parallel/a/reloc_17.md).
D hat die sechs Kurven neu bestimmt und setzt für jedes
nicht veröffentlichende COMPB den engeren Preis ein. Die
Zeitnull für die ersten zwei Spalten mit Fristen ist das sichtbare
B-Flag. Für die letzte ist es der Zählerüberlauf.

| Zulässige E-Abstände in Ticks | COMPB mit / ohne ADC-Veröffentlichung | Bis OCR0B ohne laufendes B | Bis OCR0B mit laufendem B | Bis Überlaufquittung |
|---|---:|---:|---:|---:|
| 15 bis 254 | 992 / 632 | 3.946 | 3.935 | 15.063 |
| 16 bis 254 | 992 / 632 | 3.946 | 3.378 | 14.962 |
| 18 bis 254 | 1.132 / 632 | 3.946 | 3.518 | 15.102 |
| Ab 30 mit legal aufgeteilten Wartezeiten | 1.402 / 690 | 3.946 | 3.817 | 14.779 |
| Strikte Frist | | 4.032 | 4.032 | 16.384 |

## Voraussetzungen für die Auswahl einer Zeile

* Normale Timer0-Uhr mit Vorteiler 64 und durchgehenden 4.096
  Takten je B-Flag. Timer1 in CTC je CPU-Takt. Gültige Register,
  Stack, Speicherzugriffe, Rückkehr und Eigentümer wie bei den
  [frühen Timer1-Rückwegen](wrap_early.md). Nur Timer1 ist
  verschachtelbar und sperrt sich selbst. Sieben geprüfte Vektoren,
  keine fremden Eingriffe, kein Reset oder Abschalten der Uhr im
  Fenster. Die Heizprüfung bei COMPA ist erfolgreich.
* Die ersten drei Zeilen verlangen die Untergrenze auch für jeden
  positiven Rest einschließlich des beim Eintritt vorgefundenen
  Werts. Für Zeile vier ist ein kurzer letzter Teil nach einem
  vollständig abgelaufenen 254er-Stück gemäß
  [Teilungsnachweis](../../solo_timer_chunks.md) zulässig.
  Diese Ausnahme gilt nur in dieser Zeile. DIR wartet 40 Ticks.
* Regulärer PWM- und ADC-Ablauf mit gültiger Vorgeschichte.
  In den ersten drei Zeilen werden die vier privaten
  Zustandsvariablen ausschließlich wie im geprüften HAL benutzt.
  Die ersten beiden verlangen zusätzlich höchstens eine
  TOV3-Quittierung je COMPB. Die [Vorlaufbedingung](b_once.md)
  gilt auch für den ältesten angeschnittenen Dienst. Bei warmem ADC
  mit Wandlungszeit bis 14 × 128 genügen 64 fristgerechte B seit
  einem bekannten gültigen Stand. Diese Zeit belegt für sich noch
  keine frische Probe für jeden einzelnen Heizkanal.
* Alle Werte sind bedingte Obergrenzen. Ein Intervallwert aus
  einem EEPROM-Einzelfeld genügt für die Zuordnung einer Fahrt
  zu einer Zeile nicht. Unter 15 oder bei kürzeren Folgeresten
  bleibt die Rechnung außerhalb der letzten Zeile offen.

## Neubestimmung

[Register und Ladebild](solo6_sites.py) vergleichen 248.392
geladene Bytes nach Auflösung von 177 Sprungstummeln, einem
Konstruktorzeiger und 269 Einträgen in 13 Tabellen. Die direkten
Timer0- und Timer1-Schreibstellen, das Fehlerbyte und alle 28
Bytezugriffe zum Schreiben des Rests ab 0x0a46 werden separat
geprüft. Das Bild #3002 liefert die alten Ortsnamen. Die aktuellen
Orte folgen aus eindeutigen Funktionen und Offsets. Die
[44 vollständigen COMPA-Wege](solo6_long.py) lassen beide
Entscheidungen über die Stückgröße offen. Einschließlich zehn
Eintrittstakten kosten die Wege bis zu 161 beim Warten, 236
beim Schritt, 188 bei DIR und 170 beim Abschalten.

[Vordergrund](solo6_fg.py) und [Vektoren](solo6_irq.py) liefern
die tatsächlichen Kurven für bis zu 23 offene Befehle. Die
681 Vordergrundkontexte mit 107.656 Zuständen schließen fünf
EEPROM-Stellen ein. Die 280 Zustände vor der ersten Timer1-Öffnung
enden bei frühem RETI hinter Abschalten oder Schreiben von TOP
3.000. Dafür reichen 306 Takte. Der reguläre Eintritt bis zur
ersten Öffnung kostet höchstens 400, mit den ersten beiden
Fortsetzungen 404. Eine neue E-Freigabe ist an der Schreibstelle
mit 262 Takten eingerechnet. Die sechs Kurven sind trotz geänderter
Adressen gleich zum Kontrollwert in [wrap_early](wrap_early.py).

Die breite B-Rechnung setzt den Ausschluss von gleichzeitigem
Heizrahmen und Tastenscan voraus. Mit den zusätzlichen
PWM-Bedingungen kostet der Rumpf ohne neue ADC-Probe höchstens
593, mit Zählerschritt 622. Bei Veröffentlichung und null, einer
oder zwei TOV3-Quittierungen sind es 853, 982 und 1.122.
Zehn Eintrittstakte kommen hinzu. Zwischen zwei Veröffentlichungen
liegen mindestens 32 Übernahmen. Der Graph prüft die drei direkten
Schreibstellen des Zählers 0x04d5 bei 0x5ef4, 0x2b97a und 0x2bbc2.
Damit ist nur ein B je geprüftem Fenster mit dem höheren Preis
anzusetzen. Für B bleibt die vorsichtige Grenze von 112 ab Auswahl
bis OCR0B bestehen. Der maximale Auswahlverzug ist in allen Zeilen
daher mit 3.834 angesetzt.

Die [Zusammenführung](solo6.py) wiederholt die
[gemeinsame Fensterrechnung](timer_floor.md) und den
[Sonderfall bei 15](floor15.md). Dort kann ein einzelnes
veröffentlichendes B zwischen zwei A die ersten drei Öffnungen
eines neuen Timer1 belegen. Für den Überlauf ist der kürzere
Hilfshorizont in der jeweiligen Herleitung maßgeblich. Eine
Unterschreitung von 16.384 allein wäre kein hinreichender Test.
Die [Gegenproben](solo6_test.py) prüfen verkürzte Abstände,
abweichende Kosten, Kurven und unpassende Eingaben.

## Wiederholung

Wie beim [Paarlauf](x_pair.md#wiederholung). SOURCE ist f37aed6b
mit den dort genannten Quellen und zusätzlich den in
[wrap_graph.py](wrap_graph.py) gebundenen Prüfwerkzeugen sowie
Repetier/Motion.cpp, HAL.cpp, PhysicalEClock.h und ExtrusionOutput.h.
Alle Befehle ab research/task0032-ports. OUT liegt außerhalb von Git.

```sh
set -e
python3 -B -m parallel.d.x_pair 3006 "$SOURCE" 3002.zip 3006.zip 1442.zip > "$OUT/3006.json"
for part in fg sites irq long
do
    python3 -B -m "parallel.d.solo6_$part" "$SOURCE" 3002.zip 3006.zip 1442.zip "$OUT/3006.json" > "$OUT/$part.json"
done
python3 -B -m parallel.d.solo6 "$OUT/3006.json" "$OUT/fg.json" "$OUT/sites.json" "$OUT/irq.json" "$OUT/long.json" > "$OUT/solo6.json"
python3 -B -m unittest parallel.d.solo6_test
```

Die fünf Eingabedateien sind in solo6.py an SHA-256 gebunden.
SHA-256 der sortierten Ergebniszeile mit LF
`052b888794b064a8cc593af331fa313b3b01013e167a131c534e5c8027f7a8b1`.
