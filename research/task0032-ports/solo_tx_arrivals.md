# Solo X44 · Welche Rückkehrstellen kommen beim Druck zusammen?

**In den vier Simulationen trifft keine der 1.128 verschiedenen TX-Ankünfte auf eines der [845 offenen Paare](solo_tx_prefix.md).** Adressen aus beiden Spalten werden getrennt erreicht. Diese Prüfung zählt konkrete Ausführungen mit den Sendepausen 0, 200, 275 und 500 ms vor N238. Andere Zeitlagen bleiben möglich.

[Der Beobachter](solo_tx_arrivals.py) ergänzt die [Simulation vom Bootloader bis M400 und M114](solo_endpoint_print.md). Er verzweigt den identischen Anfang vor der Sendepause in vier Fortsetzungen. [Der Abgleich](solo_tx_arrivals_check.py) prüft den Anfang, alle vier Bewegungsfolgen mit den bisherigen Kontrollen und den vollständigen Inhalt des unabhängigen Referenzlaufs ohne Pause. Er rekonstruiert jeden nächsten Timer1-Vergleich aus dem Zeitpunkt der Zählerprobe, der TOP-Auswahl und der Verspätungsgrenze. Das Lesen des niedrigen Bytes erfolgt im zweiten Takt von LDS.

| Pause | Timer1-Eintritte | Davon an einer der 191 Vordergrundstellen | TX in Timer1 | Bytes während dieser TX |
|---:|---:|---:|---:|---:|
| 0 ms | 18.906 | 69 | 859 | 1 |
| 200 ms | 18.906 | 71 | 859 | 1 |
| 275 ms | 18.909 | 76 | 820 | 3 |
| 500 ms | 19.977 | 76 | 807 | 1 |

Bei den in mehreren Fahrten wiederkehrenden TX-Zeitpunkten müssen die Beobachtungen einschließlich Timerphasen, Zählerstand der Queue, aktivem Zeiger und zulässigem Sendefenster übereinstimmen. Daraus ergeben sich 1.016 verschiedene Adresspaare. 377 der 1.128 Starts betreffen TX-Stellen mit möglicher früher Rückkehr aus Timer1. 127 Starts erreichen eine der 15 TX-Stellen der offenen Paare. Bei keinem dieser Starts liegt der unterbrochene Vordergrund an einer der 191 zugehörigen Stellen.

## Längere Intervalle

Bei keinem Timer1-Eintritt steht der Vordergrund bei 0xe438. Alle acht Timer3-Synchronisierungen pro Lauf liegen innerhalb eines COMPB-Dienstes. Die beobachteten Heizmasken sind 0 und 2. Die TX-Stelle 0xe7f6 tritt nie auf. 0xe802 tritt zweimal im gemeinsamen Anfang auf. In beiden Fällen liegt das nächste Vergleichsflag deutlich nach der [Grenze von 521 Takten](solo_tx_handoff.md).

| TX-Auswahl | Vordergrund | Anforderung | TCNT1 | Vergleich nach RETI | B nach TX |
|---:|---|---:|---:|---:|---:|
| 125.505.730 | 0x8b6a | 4.878 | 1.814 | 2.953 | 3.326 |
| 140.057.618 | 0xf162 | 3.434 | 1.481 | 1.842 | 430 |

Der zweite Start liegt außerhalb der gemeinsamen 10.196 Phasen. In beiden Fällen gibt es keinen Sendekredit für ein während TX endendes G1-Byte. Bei Takt 125.804.914 erreicht die Adressprüfung einmal einen möglichen Weg zur E-Neufreigabe im Vordergrund. Die Queue hat bei Eintritt 40 Einträge. Auch hier fehlt ein solches Sendefenster. Der Queue-Zähler bei Eintritt ersetzt die [geschützte Belegungsprüfung](solo_adc_rearm.md) nicht.

## Sendefenster und Flanken

Der Prüfer rekonstruiert die [80.450 möglichen ersten Bytezeiten](solo_rx_windows.md) und die 1.008 mit passendem G1-Kredit. 862 betreffen den Anfang von N238, je 73 die beiden Positionen in N240. Diese Zeiten liegen in 14 unterschiedlichen TX-Diensten. Fünf dieser Dienste liegen außerhalb der gemeinsamen 10.196 Phasen. Im unveränderten Datenstrom endet das Byte mit Index 56 während TX, bei 275 ms zusätzlich die Bytes 5.027 und 5.028. Jeder Index zählt ab null.

Die Befehlsbestätigung auf der Leitung kommt bereits vor dem letzten X-Schritt. Für den Abschluss zählt die Ausführung des nachfolgenden M114. Jeweils 611 Takte nach der letzten X-Flanke sinkt die Queue auf null. Danach folgen noch zwei E-Pulse rückwärts. Der Nettostand ist 896.

| Pause | Physische E-Pulse | Kleinster Abstand der E-Anstiege | Letzte E-Fallflanke nach letztem X-Anstieg | Bis M114 ab letzter E-Fallflanke | Bis M114 ab letztem COMPA-Ende |
|---:|---:|---:|---:|---:|---:|
| 0 ms | 910 | 2.553 | 3.547 | 17.913 | 15.353 |
| 200 ms | 910 | 2.555 | 3.548 | 20.566 | 18.006 |
| 275 ms | 936 | 2.559 | 3.608 | 20.549 | 17.959 |
| 500 ms | 926 | 2.557 | 3.579 | 20.494 | 17.933 |

Alle Abstände sind CPU-Takte. Die Simulation enthält je sieben engere COMPA-Auswahlabstände unter 2.470 Takten, bei 275 ms zehn. Der erste Dienst kostet dann 145 Takte und erzeugt keinen Puls. Der zweite kostet 231 und erzeugt einen. In den vorangehenden 2.531 Takten vor dem ersten Dienst liegt jeweils kein verschachtelter TX-Start. Ein allgemeiner Mindestabstand für alle Dienste oder ein durchgehender Zeitnachweis folgt aus den vier Fahrten nicht. `releaseProof=False`.

## Reproduktion

Aktive Assertions und dieselben Quellen und Eingaben wie bei [solo_endpoint_binary.py](solo_endpoint_binary.py) und [solo_tx_prefix.py](solo_tx_prefix.py) verwenden. REF und BASE bezeichnen den Referenzstand und das Arduino-Archiv von #2992. CURRENT und ZIP sind der saubere Programmstand 1b16d032 und das Archiv #2995. OBSERVER ist der Beobachterstand 0e71ea8a. BIN und DIR müssen neu sein.

```sh
python3 -B "$R/solo_endpoint_audit.py" prepare "$ZIP" "$APP"
python3 -B "$R/solo_endpoint_binary.py" "$REF" "$BASE" "$BOOT" "$OBJDUMP" "$APP" "$ZIP" "$BIN"
python3 -B "$R/solo_tx_arrivals.py" "$REF" "$BASE" "$BOOT" "$OBJDUMP" "$APP" "$ZIP" "$DIR"
python3 -B "$R/solo_tx_arrivals_check.py" "$CURRENT" "$OBSERVER" "$ZIP" "$BIN" "$DIR"
```
