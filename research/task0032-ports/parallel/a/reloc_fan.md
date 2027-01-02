# H2 · N197 mit laufender Bauteilkühlung

**12.160 Paketstarts je X44-Programm.** In jedem Versuch gelangen
alle 19 Bytes in den Empfangsring. Die engste Zweiergruppe mit
tatsächlich folgendem Byte endet 22 Takte vor dessen Eintreffen.
Die bedingte Kostenrechnung lässt für diese Gruppen mindestens
acht Takte. Das ist eine Aussage über diese Spuren im Modell.

## Geänderte Vorgeschichte

Stand 02.01.2027, RF2000-X44 Solo, Arduino #3006 und Native #1442.
Die ELF-Dateien stimmen je Bauweg mit #3007 und #1443 auf 64cd6eef
überein. Ausgangspunkt ist die [V1-Folge mit N197](reloc_x_adc.md).
Der [Sender](reloc_fan.py) ersetzt die Abfrage M105 auf N160 durch
das gültige Paket M106 S128, vollständig mit Prüfsumme. Die fünf
Paketplätze, die 640 Takte je Byte und die Antwortsteuerung bleiben
erhalten. Dadurch ändern sich Paketlänge, Antwort und Zeitverlauf.
Ein reiner Effekt der zusätzlichen PWM-Arbeit lässt sich so nicht
isolieren.

Der X19-Test bleibt aktiv. X24 darf jetzt schalten. Der Beobachter
fordert bei jeder PA5-Änderung den programmierten Ausgang und
COMPB. Der erste nichtleere Sollwert bei 169597622 ist 80, am
Eintritt ist Kickstart beendet und der Teiler steht auf 3. Bis
dahin neun abwechselnde Flanken an SBI 0x2b85c und CBI 0x2b816.
Die Antwort lautet Fanspeed 128. Aus diesem Versuch folgt keine
gemessene mechanische Lüfterdrehzahl.

Bei 182906880 endet die Bestätigung von N192. Der Sender verzögert
N197. Der nächste betrachtete Regler beginnt bei 183302821 mit
X=5125 anstelle von 5132. Y=194, Z=1792 ohne offene Korrektur,
E netto 537, Pending null und Vorhalt sechs. Ein Kommando und
40 Bewegungsplätze sind belegt. Im Empfangsring stehen N193 bis
N196. Alle 3.354 vorangegangenen Binärbytes und die 72 vorbereitenden
Bytes sind mit den Lesezeitpunkten abgeglichen.

## Vollständiger Bereich um B42240

[Alle Versuche](reloc_fan_body.py) beginnen mit dem berechneten
CPU-Zustand am Reglereintritt. Nur der künftige Sendetermin von
N197 variiert. Für Byte k von 1 bis 19 gilt
`Start = 183340544 − 640 × k + i`, i von 0 bis 639. Das Byteende
liegt damit zwischen B42240 und B42240+639. 12.160 unmittelbar
aufeinanderfolgende Paketstarts, von 183328384 bis 183340543.
Die getrennte späte Kontrolle mit Start 189000000 erhält bis zur
Rückkehr kein Byte. Beide Abbilder starten unabhängig.

| k | Zweiergruppen | Bis UDR max. | Bis RX-Rückkehr max. | Bedingt max. |
|---:|---:|---:|---:|---:|
| 1 | 38 | 618 | 751 | 964 |
| 2 | 181 | 745 | 878 | 900 |
| 3 | 176 | 745 | 878 | 900 |
| 4 | 181 | 745 | 878 | 900 |
| 5 | 176 | 745 | 878 | 900 |
| 6 | 179 | 745 | 878 | 900 |
| 7 | 94 | 641 | 773 | 955 |
| 8 | 104 | 698 | 831 | 955 |
| 9 | 369 | 869 | 1002 | 1016 |
| 10 | 231 | 869 | 1002 | 1027 |
| 11 | 341 | 805 | 1109 | 1123 |
| 12 | 246 | 805 | 1109 | 1123 |
| 13 | 217 | 807 | 939 | 962 |
| 14 | 413 | 807 | 939 | 1080 |
| 15 | 606 | 951 | 1193 | 1207 |
| 16 | 561 | 954 | 1258 | 1272 |
| 17 | 561 | 953 | 1257 | 1271 |
| 18 | 563 | 952 | 1256 | 1270 |
| 19 | 328 | 955 | 1259 | 1273 |

Die [Paarprüfung](reloc_fan_check.py) verlangt Bytegleichheit
der Aufnahmen, einschließlich COMPA- und B42240-Befehlswegen.
Je Bild 231.040 gelesene Bytes in 225.475 Gruppen, davon 5.565
mit zwei Bytes. 4.033 erste Lesezugriffe liegen beim nächsten
Byteende oder danach, darunter 25 Gleichstände. Ein belegtes
Empfangsregister bedeutet noch keinen Verlust.

* **Start 183328959.** Die Bytes 18 und 19 enden bei 183340479
  und 183341119. Die Rückkehr erfolgt bei 183341483 und 183341738.
  Der erste Lesezugriff bei 183341434 hat Alter 955. Die Gruppe
  dauert 1.259 Takte. Das nächste rechnerische Byteende bei
  183341759 ist 21 Takte später. Es gibt hier kein zwanzigstes Byte,
  und N198 ist noch nicht freigegeben.
* **Start 183330879.** Die Bytes 15 und 16 enden zu denselben
  Zeiten. Die zweite Rückkehr bei 183341737 liegt 22 Takte vor
  dem tatsächlichen Byte 17. Dieses wird bei 183341827 gelesen.
  Das ist der engste Fall der 5.250 Zweiergruppen im Paketinneren.
  Die übrigen 315 enden mit dem Paket.

Für 1.411 Gruppen reichen die groben Kosten nicht. Die
[verknüpften Befehlswege](reloc_x_prices.py) bestätigen bei B42240
jeweils den eingeschalteten Lüfter und 525 Takte innerhalb der
[phasengebundenen 534](reloc_x_adc.md). COMPA bedient genau einen
E-Puls in 231 Takten und den leeren Dienst in 145 Takten.
U ist die Restzeit auf der jeweils ausgeführten Spur einschließlich
verbliebener Timer1-Arbeit. Im engsten Fall sind es
345 + 164 für zwei RX + 534 für B + 145 für A + 85 für den
Überlauf, zusammen 1.273 von 1.280. Für die Zweiergruppen mit
wirklichem Folgebyte höchstens 1.272. Diese Grenzen setzen U,
die vorliegenden Flags und die jeweilige Auswahl voraus.
Eine veränderte Auswahl muss neu bewertet werden.

## Gemeinsame Zeitachse

Je Start 15 oder 16 positive X-Schritte, ein freigegebener
Queue-Platz, eine E-Buchung und ein positiver E-Puls. Bei 2.806
Starts liegt die E-Flanke zwischen Byteende und RX-Rückkehr,
bei 11.023 die ADC-Veröffentlichung. B42240 veröffentlicht Kanal 2
nach 412 bis 744 Takten. Die Überlaufreihenfolge liefert 3.566
Zeitstempel 11455 und sonst 11456. Alle 19 Bytes sind bereits
bei der Rückkehr aus dem Watchdog-Aufruf im Ring.

| Größe in Takten | Ergebnis |
|---|---:|
| COMPA bis Auswahl | ≤ 640 |
| COMPB und Überlauf bis Vektorbestätigung | ≤ 383 und ≤ 927 |
| Timer1 bis Auswahl und RETI | ≤ 521 und ≤ 5.222 |
| Heiz-CLI und Bett-CLI ab Eintritt | 20.981 und 51.839 bis 53.930 |
| WDR und Rückkehr ab Eintritt | 55.157 bis 57.248 und 55.172 bis 57.263 |
| Mindestabstand zu bisherigen Timer3-Schutzgrenzen bis zum Store | 1.575.218 und 1.549.943 |
| Mindestabstand zur bisherigen Timer5-Schutzgrenze bis zur Rückkehr | 1.547.436 |

## Wiederholung

Wie [bei der alten Folge](reloc_x_adc.md) mit denselben
Importpfaden, Werkzeugen und unveränderten Checkouts. Zwei neue
Verzeichnisse außerhalb von Git verwenden. 25 verworfene
Gegenproben, davon sechs am Vorlauf, 16 an den Ereignissen und
drei an Zustand und Befehlswegen. Beim ursprünglichen Lauf endete
ein Rechenprozess mit Signal 9. Die Blöcke 16 und 5 des Arduino-
Bildes wurden vollständig aus dem erhaltenen Eintrittszustand
wiederholt. Beide sind im vollständigen Paarabgleich enthalten.

    pypy3 -B parallel/a/reloc_fan.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 3006.zip "$A"
    pypy3 -B parallel/a/reloc_fan.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 1442.zip "$N"
    python3 -B parallel/a/reloc_fan_check.py "$FW" "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip "$A" "$N"

| Eingabe je Bild | SHA-256 |
|---|---|
| prefix.json | `08283d0ba32d0c476421bb8e9b3c3136bdd667887ca96654c4303a0a2452022a` |
| control.json | `50c8985396d04a353a74a8c106ba924399f24bf4133aeaf189f73bc589ae1bef` |
| Alle 19 JSONL-Dateien in ORDER | `961a774bb8ec443317c66eb15d50941acf4e38a686d026bbf9ffac429f7b1a52` |
