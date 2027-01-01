# RF2000-X44 Solo, reine E-Folge mit I = 36

Der [Prüfer](reloc_capacity.py) bestätigt die bildabhängigen
Voraussetzungen aus [Bs Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/revised_capacity.md)
am Pilotprogramm 9c95d83b mit Quellbaum f37aed6b. Ab ausgeglichenem
Start bleibt der **Nettosaldo p = q zwischen −4 und +4**, auch bei
Richtungswechsel. Vorhalt h = 0. Das gilt bedingt für reine E-Zeilen.
Ein gehaltener Einzelschritt kann durch die Gegenrichtung entfallen.
Ein Ende ohne weiteren Vergleich ist damit nicht gesichert.

## Voraussetzungen und Dienst

Advance aktiv, 16 MHz, 280 E-Schritte/mm, kein anderer Auftrag,
keine Pause, Störung oder Rücksetzung. Die Timer müssen die
geplanten Abstände ab dem Anker auch über Zwischenereignisse und
Zeilenwechsel mit höchstens vier Takten Unsicherheit einhalten.
Timer1 sperrt sich selbst. Fälliges COMPA bleibt sichtbar und
muss an der ersten Pflichtöffnung ausgewählt werden. Die allgemeine
Auswahlzeit gehört in die getrennte Prüfung.

* Das eingerichtete Programm liefert Bs E-Schrittweite und
  Achsgrenze. In allen 3.969 Klassen der oberen Halbwörter verhindert
  die Marge von mindestens 76 ein Auslassen der Achsenteilung
  unter 2.303 Takten. Damit gilt vMax ≤ 6.947 und die Periode
  beträgt mindestens 2.304 Takte.
* Ab Beginn des Dekrements bei `0x3730e` nach einer Grundbuchung
  bis zum Timer1-Anker bei `0x37336` vergehen 32 eigene Takte.
  Mit den [118 bis zur ersten Pflichtöffnung](reloc_credit.md)
  bei `0x2c01c` sind es mindestens 32 + 2.304 − 4 + 118 = 2.450
  bis zur nächsten Öffnung. Das deckt die 2.436 nach einem Puls.
* Vom Eintritt `0x36c22` bis zur Grundbuchung `0x36e7a` vergehen
  vorwärts 206 und rückwärts 208 Takte. In den 18 COMPA-Fällen
  verbleiben ab Zählerprobe mindestens 46 bis Rückkehr.
  46 + 206 + 2.450 = 2.702 deckt die 2.692 nach Warten oder DIR.

Ab Betrag zwei erlauben diese Abstände höchstens zwei weitere
Buchungen bis zum ersten Puls. Bei fortbestehendem Bedarf folgt
mindestens ein Puls pro Buchungsabstand. Der Prüfer übernimmt Bs
Zustandsabschluss mit exakt 13 Paaren aus Saldo und verbleibenden
Abständen. Die synthetische Probe startet an den Aufnahmegrenzen
+16.384 und −32.767. Erst nach zwei Pulsen gelingt die erste Buchung,
danach genügt jeweils ein Puls. Der ECMP-Rest bleibt unverändert.

## Gegenrichtung und laufende Uhren

Mit entgegengesetztem DIR, Wartewort 40 und altem Ziel einen
Zählerschritt nach 255 wird nach Buchung zwei gewartet, nach drei
die Richtung gewählt und nach vier der erste Schritt ausgegeben.
Das ergibt ±4 und dann ±3 bei einzeln eingesetzten Diensten.
Es ist kein Nachweis, dass eine konkrete Zeitachse ±4 erreicht.

Mit beiden laufenden Uhren und anfänglich entgegengesetztem DIR
entstehen je 2.800 Buchungen und Pulse, keine Ablehnung oder
Gleichzeitigkeit beim Flaglöschen. Der Zuschlag 419.431 / 2²³ bleibt
wie sein Rest (vorwärts 2²³ − 1, rückwärts null) ohne Wirkung.

| Befehl | Letzte Buchung | Letzter Puls | Maximaler Betrag | Ende p / h |
|---|---:|---:|---:|---:|
| G1 E10 F1500 | 8.737.528 | 8.737.853 | 2 | 0 / 0 |
| G1 E-10 F1500 | 8.715.161 | 8.715.507 | 2 | 0 / 0 |

CPU-Takte ab dem ersten Timer1-Termin zur Aktivierung der vorbereiteten
Queue. Timer0 mit Vorteiler 64 und Phase null. Nur Timer1 und COMPA,
einschließlich Verschachtelung. Leerlauf im Vordergrund. Die Werte
sind Modellbeobachtungen ohne Freigabe oder Hardwareversuch.

## Aufruf

[Eingaben und B-Stand d9390045](reloc_ewait.md#reichweite-und-wiederholung)
wie bei der M400-Prüfung. Zusätzlich werden fünf Maschinenfunktionen,
vier weitere Python-Module von B sowie `MotionPlanner.cpp` und
`PhysicalEClock.h` gebunden. Die Archivaufrufe dienen der getrennten
Nachprüfung der offiziellen Bilder.

```sh
set -- "$FW" "$PORTS" "$B_DIR" "$OBJDUMP"
P="$PORTS/parallel/a/reloc_capacity.py"
python3 -B "$P" "$@" "$PILOT"
python3 -B "$P" "$@" "$ARDUINO" --build "$COMMIT" --sha256 "$SHA_A"
python3 -B "$P" "$@" "$NATIVE" --build "$COMMIT" --sha256 "$SHA_N" --canonical "$ARDUINO" "$SHA_A"
```

SHA-256 der letzten Pilotzeile mit `RESULT` und LF
`66c3f1efb2fca3ff92ca9228b4749fadbf167b14409ce4e59b64c0ccf1190f69`.
