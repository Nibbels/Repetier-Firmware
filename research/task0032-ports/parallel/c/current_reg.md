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
