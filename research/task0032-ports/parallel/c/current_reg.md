# Freigaben und verbleibende Enden im selben Reglerlauf

[RF2000-X44 f37aed6b](current.md). CPU-Takte bei 16 MHz, S ist
das erste Startbit N58. R bezeichnet den Eintritt bei `0x3516a`.
H₁ und H₂ sind die beiden Eintritte bei `0x2bcb0` für die Heizungen.
Die [Auswertung](current_reg.py) betrachtet alle R ab S bis zum
Aufruf von N59. Sie zählt ab dem letzten bei R vollständig gesendeten
nummerierten ok. Wenn dieses für N gilt, ist bis einschließlich
N+5 freigegeben. Ein schon beim Sender vorgemerktes Paket mit
noch ausstehendem LF zählt erst ab diesem LF. Der nächste Start
berücksichtigt zusätzlich die Modellreaktion von 640 Takten.

## Noch laufende Z-Bewegung auf Arduino #3006

In allen vier Lagen sind zwei Bewegungsplätze aktiv und eine
Z-Korrektur von +1 offen. Bei R ist die Empfangshardware leer.
Die ersten drei Spalten sind absolute Zeiten bzw. Anzahlen.
H₁, H₂ und der Start des nächsten Pakets sind **Abstände ab R**.

| S | R | RX-Ring | TX-Ring und Hardware | LF bis | Restenden | H₁ | H₂ | Nächster Start nach dem Kredit |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 144.798.601 | 144.873.649 | 95 | 11 + 2 | 58 | 0 | 12.268 | 25.679 | N64 +45.599 |
| 144.806.601 | 144.879.607 | 95 | 13 + 2 | 58 | 0 | 14.314 | 25.903 | N64 +47.699 |
| 144.812.601 | 144.886.004 | 95 | 13 + 2 | 58 | 0 | 14.647 | 25.830 | N64 +47.965 |
| 144.860.601 | 144.860.601 | 0 | 0 + 0 | 57 | 83 | 15.572 | 28.799 | N63 +53.120 |

In den ersten drei Fällen stehen N59 bis N63 komplett im Ring.
Die 71, 69 und 69 vollständig gesendeten Zeichen nach LF58
gehören zur Statusausgabe. Bis H₁ kosten die 12, 14 und 14
TX-Interrupts einschließlich Abschalten des leeren Ringes
875, 1.023 und 1.023 Takte. Der Vordergrund beansprucht jeweils
6.714 Takte. Während beider Heizabschnitte kommt kein weiteres
Ende hinzu. Die N64-Startbits liegen bereits mehr als 4.084
Takte hinter der zweiten Heizstelle.

## Ein Byteende direkt nach der zweiten Heiz-CLI

Bei R = S = 144.860.601 hat der Server N58 bis N62 freigegeben.
Die 83 Byteenden beginnen bei R + 640, ohne weitere Pause.
Bei H₁ sind 24, bei H₂ 44 Zeichen im Ring. Bis H₁ entfallen
6.702 Takte auf den Vordergrund, 5.628 auf Timer1, 1.968 auf RX,
1.194 auf COMPB und 80 auf den Überlauf. Es läuft kein TX.
Eine angenommene Mindestarbeit von 6.704 ist hier um zwei Takte
verfehlt. Diese Lage beginnt vor der Statusausgabe. Sie hat andere
Voraussetzungen als der spätere Leerlauf nach M105.

**H₂ + 1** ist das Ende des letzten Bytes von N60. Ab H₂ gilt
die folgende Folge.

| Ende | RX-Auswahl | UDR | Ringkopf | RETI | Nächstes Ende |
|---:|---:|---:|---:|---:|---:|
| +1 | +390 | +423 | +445 | +472 | +641 |

Das Alter bis UDR beträgt 422, bis zur ersten Lücke 471 Takte.
Nach der Rückkehr bleiben 169 Takte bis zum nächsten Ende.
Ein weiterer Timer1 beginnt bei +548. Kein RX-Verlust. COMPA
ist bei H₂ gesperrt, E-Saldo und Vorhalt sind null. Diese
Messung erreicht keinen produktiven X-Weg mit neuem E-Auftrag.

N58 und N59 gelangen erst bei R + 37.496 und +56.214 in die
Befehls-FIFO. Der erste TX-Interrupt wird bei +38.558 gewählt. Das LF58
bei +43.080 ermöglicht N63, LF59 bei +61.810 ermöglicht N64.
Beide Pakete schließen ohne Pause an. Der Aufruf von M105 bei
+61.803 liegt sieben Takte vor LF59. Erst frühestens nach dem
nächsten Kredit kann N65 anschließen. Tatsächlich startet es
bei +125.213. Damit sind die 83 ursprünglichen Enden, die 102
bis N63 und die insgesamt 121 bis N64 verschiedene Angaben.
SHA-256 `f291a0ce1dd4aaf1b18aebf0ace5704495938a222832ad3565639ab2fafe42e5`.

## Prüfung

[Aufnahme und Paarprüfung](current.md). In der JSON-Zeile bezeichnet
`regulators[].remaining` die Restfolge bis `through` bei R, `x` den
Abstand des ersten Endes und `z` diesen Abstand zuzüglich aller
Pausen. `details` enthält je Heizstelle die bis dahin hinzugekommenen
Enden und die folgenden 4.084 Takte, `nested` je verschachteltem TX
den unterbrochenen PC und den dortigen Pufferstand. Diese Zeitspanne
ist nur ein Sichtfenster für [Ds bedingte Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/7bc28a6004bb531f66d9b732378776d3b13ee9c2/research/task0032-ports/parallel/d/x_pair.md).
Die dort benötigte Eintrittsstelle ist separat zu prüfen.

## Nach Entleerung, Status und Nachkredit

Fünf Verläufe auf Arduino #3006 nach Entnahme von N57 bei
145.990.040. Alle fünf starten mit vier Vorstarteinträgen.
Bei R ist jeweils die UART-Empfangshardware leer, im Sender
liegen neben den gezeigten Ringbytes zwei weitere Hardwarebytes.
g zählt tatsächlich gesendete Bytes hinter dem jeweiligen LF.
x ist der Abstand des ersten ausstehenden Endes zu R. Es gibt
**keine zusätzliche Pause** bis zum letzten gezählten Ende. Somit
ist x zugleich die erste Phase plus Summe der Pausen.

| S | R | Letztes ok | g | RX-Ring | TX-Ring | Rest bis einschließlich | x |
|---:|---:|---:|---:|---:|---:|---|---:|
| 156.002.758 | 156.066.079 | 58 | 67 | 91 | 15 | 4 bis N63 | 39 |
| 156.008.758 | 156.079.318 | 59 | 64 | 84 | 18 | 11 bis N64 | 480 |
| 156.011.558 | 156.066.517 | 58 | 63 | 78 | 19 | 17 bis N63 | 81 |
| 156.013.158 | 156.066.141 | 58 | 63 | 75 | 19 | 20 bis N63 | 137 |
| 156.015.558 | 156.075.402 | 58 | 65 | 86 | 17 | 9 bis N63 | 316 |

**D kann hier keine pauschale Grenze von 16 ansetzen.** In den
beiden längeren Restfolgen sind erst 63 Statusbytes gesendet.
Sie fallen außerhalb der [Bedingung g ≥ 67](credit_bound.md).
Die zweite Zeile zeigt die [vorgezogene Quittung](credit_pre.md)
mit tatsächlich folgendem Reglereintritt. Der Start von N64 liegt
bei R − 5.280. Als nächster Kredit ist LF60 für N65 erforderlich.

Zeitpunkte als Abstände ab R. Die Kosten für TX und Vordergrund
beziehen sich auf R bis H₁ und sind in dieser Zeit bereits enthalten.

| S | Letztes Ende | Letztes UDR | Letztes RX-RETI | H₁ | H₂ | Nächster Paketstart | TX | Vordergrund |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 156.002.758 | 1.959 | 2.047 | 2.096 | 11.364 | 21.330 | 41.201 | 1.171 | 6.704 |
| 156.008.758 | 6.880 | 6.923 | 6.972 | 13.149 | 22.448 | 42.494 | 1.393 | 6.698 |
| 156.011.558 | 10.321 | 10.387 | 10.436 | 13.916 | 23.315 | 43.519 | 1.467 | 6.704 |
| 156.013.158 | 12.297 | 12.331 | 12.380 | 13.539 | 23.561 | 43.765 | 1.467 | 6.704 |
| 156.015.558 | 5.436 | 5.470 | 5.519 | 12.522 | 21.890 | 42.094 | 1.319 | 6.698 |

Im engsten Fall sind 1.159 Takte zwischen letzter RX-Rückkehr
und erster Heiz-CLI. Alle fünf nächsten Starts liegen über 18.000
Takte hinter H₂. 6.704 ist keine gemeinsame Mindestzeit. Die
niedrigeren Werte treten bei neun bzw. elf Restenden auf.
In keinem dieser fünf Abläufe wird unmittelbar vor `0x2c49e`
ein TX ausgewählt. Die Messungen belegen daher weder den kritischen
Eintritt noch seinen generellen Ausschluss.

### Verschobenes Fenster mit Reglereintritt für D

Der [Vorabfall ohne Regler](credit_pre.md) bei 144.024.319 und der
[dazu geprüfte Rechenweg von D](https://github.com/Nibbels/Repetier-Firmware/blob/3cd6fce67ffc1a8b2d79bc80176f6be571ab702f/research/task0032-ports/parallel/d/credit_shift.md)
sind von der zweiten Tabellenzeile zu unterscheiden. Bei
S = 156.008.758 tritt der Regler tatsächlich ein. **g = 64**,
damit ist die dortige Voraussetzung von 67 Zeichenzeiten hinter
LF59 hier nicht erfüllt.

* N59 gelangt bei 156.031.354 in die Befehls-FIFO, die Quittung
  bei 156.033.386 in den TX-Ring. Aufruf N58 bei 156.035.567,
  LF59 bei 156.037.919. N64 beginnt bei 156.074.038.
* Bei R = 156.079.318 warten N60–63 und die ersten acht Bytes
  von N64 im RX-Ring. Die TX-Hardware sendet noch CR und LF des
  Temperaturberichts. Im TX-Ring steht die ganze busy-Zeile.
  Damit ist der Inhalt auf beiden Seiten durch die tatsächliche
  Reihenfolge der beiden Antworten erklärt.
* Der TX beginnt bei R + 1.095. N64 Byte 10 endet 25 Takte
  nach der Auswahl bei R + 1.120. Unterbrochen wird der Vordergrund. Die
  [Empfangslücke](current_overlap.md) beträgt 507 Takte.
* Bis H₁ sind 6.698 Vordergrundtakte gemessen. Die letzte RX-Rückkehr
  liegt 6.177 Takte vor H₁. Die Aufnahme von N60 bei 156.115.211
  und LF60 bei 156.121.172 erlauben N65 erst bei 156.121.812.
  Das nächste Ende liegt 20.686 Takte hinter H₂.

Der [Paarprüfer](current_check.py) prüft in dieser Zeile die Inhalte
von N60 bis zum achten Byte von N64 sowie Temperaturende, busy,
den tatsächlich verfügbaren Kredit und die Freigabe von N65.
