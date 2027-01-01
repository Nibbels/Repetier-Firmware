# X44 Solo · Zwei Byteenden vor der Heizfreigabe

Der [Prüfer](reloc_heater.py) bestätigt Ds [Grenze für den vollständigen
Heizweg](https://github.com/Nibbels/Repetier-Firmware/blob/91227fea37034838b58084fbb216d24b5ba802db/research/task0032-ports/parallel/d/x_heater.md)
am lokalen Schichtpiloten 9c95d83b mit den Quellen von f37aed6b.
Hinzu kommt die gemeinsame Grenze für TOV3 aus [dem ADC-Vorlauf](reloc_adc.md).
Einheiten sind CPU-Takte. Zeitnull ist die TX-Auswahl vor CLI `0x2c07a`
im alten Timer1. Dieser hat den Vordergrund unmittelbar vor der Heiz-CLI
`0x2bcb0` nach dem Sichern von SREG mit gesetztem I unterbrochen.

## Was die Aussage voraussetzt

* Wacher AVR, intakte Uhren und Speicher, reguläre Prioritäten, geschützte
  Register und Rückkehr. Nur Timer1 kann unterbrochen werden und maskiert
  sich selbst. Keine Störung und kein Timer3-Vergleichsdienst im Fenster. Das laufende
  Timer0-Raster hat keine alten B- oder Überlaufflags. E-Intervall 36,
  Rest 0, 36 oder 40, keine erneute Freigabe. COMPA (A) bleibt danach
  gesperrt oder hat als Folgeabstand mindestens 36 Ticks.
* Beide Hardwareplätze sind frei und im RX-Ring ist Raum für zwei Bytes.
  Erstes Ende ab +1 während TX, mindestens 640 zwischen Enden. Bis zur
  ungekürzten Grenze insgesamt höchstens zwei Abschlüsse einschließlich
  eventueller neuer Sendefreigaben. Der Nachweis endet bei der ersten
  RX-Rückkehr ohne weiteres anstehendes Byte. Ein späteres zweites Byte
  beginnt ein neues Fenster. Die tatsächliche Drahtlage bleibt gesondert
  mit der Bewegung zu verbinden.
* Für den breiten Fall führt der neue Timer1, falls er eintritt, zu
  X-STEP an `0x37022` mit Rückkehradresse `0x2c148`. Für die reguläre
  Zeile genügt alternativ Wartezeit oder die [aktive Linie von D](https://github.com/Nibbels/Repetier-Firmware/blob/91227fea37034838b58084fbb216d24b5ba802db/research/task0032-ports/parallel/d/x_stores.md)
  mit E-Bit, positiven Restschritten, gültiger Richtung und Epoche,
  zulässiger Z- und E-Aufnahme, ohne Pause, Bremsung oder Direktfahrt.
  Die engste Zeile verlangt zusätzlich, dass kein nominaler Z-Schritt
  fällig ist. Eine ausgeglichene Z-Korrektur allein belegt das nicht.

## Erneute Verknüpfung

Datenrollen und Befehle stimmen an 8.032 Adressen mit der Zuordnung aus
#3002 überein. Für Timer1, A, Überlauf, RX und TX stimmen an 7.849
Befehlsadressen auch Graph, Masken und Kantendauer. Das alte Archiv
dient als Zuordnungshilfe. Die Zeiten stammen aus dem Piloten. Für
`Printer::extrusionOutput` gilt 0x0a3d, für `requestedDuty` 0x07f4.
Beide offenen TX-Kontexte haben bis RETI keine zweite Öffnung.
Die verbleibende Eigenzeit ist je höchstens 501. TX braucht höchstens
84, RX 82, UDR0 wird nach 33 gelesen. Überlauf kostet bis zu 85.

Nach RETI muss die Heiz-CLI laufen. Alle 651 Kontexte des Heizwegs G
führen bis SREG bei `0x2bccc` und RJMP zum ersten POP bei `0x2bc8c`.
Von dort bis zu den nächsten Öffnungen sind es je zwei Takte.
Für den folgenden Timer1 ergeben sich die ersten fünf Öffnungen ab
Auswahl einschließlich acht Takten für Eintritt und Sprung.

| Folge-Timer1 | Öffnungen | RX1 gelesen | RX2 gewählt | RX2-RETI | RX2-RETI mit gemeinsamem TOV3-Vorlauf |
|---|---|---:|---:|---:|---:|
| X, alle Vorgänger | 374, 375, 376, 589, 724 | 3.818 | 4.002 | 4.084 | 3.433 |
| Regulär | 202, 203, 204, 381, 516 | 3.610 | 3.794 | 3.876 | 3.225 |
| Regulär ohne nominalen Z-Schritt | 202, 203, 204, 381, 486 | 3.610 | 3.764 | 3.846 | 3.195 |

**Keine Lesefrist für einen fortlaufenden Strom.** RX1 bezeichnet
das erste Ende während TX. Die Tabelle gibt seine späteste UDR0-Lesung
ab TX an. Bereits ab +1 könnte bei lückenloser Folge ein drittes Byte
bei +1.281 enden. Der Nachweis einer Lesung davor gelingt so nicht.
RX2 wird nur bei weiter anstehender Anforderung nach RX1 berücksichtigt.
Für die breite Zeile setzen wir auch bei Verwendung der letzten
Spalte voraus, dass bis einschließlich +4.084 kein drittes Ende
eintritt, für die beiden regulären Zeilen entsprechend bis +3.876
bzw. +3.846. Das genügt für den begrenzten Rückstand bei zwei freien
Hardwareplätzen. Eine generelle RX1- oder RX2-Frist für beliebig
viele Folgebytes bleibt offen.

Vor RX2 können A, COMPB (B), Überlauf und RX1 liegen. Bei h Diensten
vor dem neuen Timer1 und k insgesamt zählen höchstens 2h plus die
(k−h+1)-te Öffnung, ohne Timer1 höchstens 2k. Im breiten Fall reichen
bei k=4 daher 724. Ab A-RETI verbleiben bis RX2-Auswahl höchstens
2 + 82 + 1.402 + 85 + 724 = 2.295. Wegen 2.295 < 37 × 64 + 1 − 48
scheidet ein zweites autonomes A aus. Ab TX reichen 84 + 501 + 862 +
262 + 82 + 1.402 + 85 + 724 = 4.002 < 4.096. Auch ein zweites B
oder ein zweiter Überlauf scheiden damit aus. Mit dem gröberen
B-Preis von 1.567 scheitert die erste Ungleichung. Drei weitere
Gegenproben erlauben ohne Z- oder E-Aufnahme ein vorzeitiges RETI.

## Ein gemeinsames Überlaufbit

| Erreichte Synchronisierungen | 0 | 1 | 2 | 3 |
|---|---:|---:|---:|---:|
| Heiz-CLI bis vor den ersten POP | 442 | 582 | 722 | 862 |
| B einschließlich Eintritt und RETI | 1.031 | 1.171 | 1.311 | 1.402 |

Der B-Graph zählt 17.013 Zustände ohne Verfeinerung von Timer3 oder
privaten Speicherwerten. Jedes Erreichen von `0x2a9b6` setzt ein
abgefragtes TOV3 voraus und führt zur Quittung bei `0x2aa72`.
Die ersten drei Ergebniswerte pro Zeile der RX-Tabelle erlauben
alle Zweige. Erst die letzte Spalte verwendet den zusätzlichen Vorlauf.

Wenn bei TX mindestens 64 reguläre, fristgerecht abgeschlossene B
mit den ADC-Bedingungen vorliegen und kein B aussteht, liegt der
letzte TOV3-Test einer Veröffentlichung höchstens 64 × 4.096 zurück.
Bis zum Ende des bereits unabhängig begrenzten Rückstands reichen
64 × 4.096 + 4.084 < 65.536 × 256. Bei laufendem Timer3 /256,
gültiger Flagzuordnung und ausschließlich den geprüften Zugriffen
kann deshalb höchstens eine Quittierung auf G und B zusammen entfallen.
Die Obergrenze ist max(442 + 1.171, 582 + 1.031) = **1.613**.
Für den Abstand ab A-RETI bleibt vorsorglich der größere B-Wert
1.171 stehen. Keine zusätzliche Behauptung über den Vorlauf eines
konkreten Pakets oder über kontinuierlichen Empfang.

## Wiederholung

CPython ab 3.11 mit aktiven Assertions und NetworkX 3.4.2. D bezeichnet
den Ordner `parallel/d` auf 91227fea. Die elf benutzten Skripte und
die Quellen werden vor dem Lauf über Prüfsummen gebunden. Der Pilot
wird über sein ELF geprüft und erhält keinen CI-Status.

```sh
python3 -B reloc_heater.py "$CHECKOUT" "$D" 3002.zip "$X44_DIR" "$OBJDUMP"
```

SHA-256 der sortierten JSON-Zeile mit LF
`7169cc404527a1855534278d5ad36b8d819fbfac76a64ad461bfbc3cb87b0e4d`.
