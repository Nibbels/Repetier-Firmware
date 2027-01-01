# X44 · Welche Dateien und Prüfungen die CI verwendet

[link_consumers.py](link_consumers.py) vergleicht den
[Ausgangsstand c48c392c](https://github.com/Nibbels/Repetier-Firmware/tree/c48c392c0f0d8cd2fa074e57079126c48d5ed70c)
mit dem jeweils ausdrücklich genannten Nachfolger. Als Eingabe
dienen saubere, vertrauenswürdige Git-Arbeitsverzeichnisse und
die vollständigen Originalarchive. CPython ab 3.11 mit aktiven
Assertions. Die beiden Archive #3000 und #1436 sind fest gebunden.
Die Prüfsummen für den Nachfolger stammen aus dem unabhängigen
CI-Abgleich.

```sh
python3 -B link_consumers.py "$BASE" "$ZIP3000" "$ZIP1436" \
  --candidate "$TREE" "$ARDUINO" "$NATIVE" --pins "$REV" "$SHA_A" "$SHA_N" \
  --tools "$AVR_GCC_TAR_BZ2"
```

Ohne `--candidate` und `--pins` läuft ausschließlich die Referenz.
Die optionale Paketprüfung mit `--tools` benötigt GNU `ar` und das
Binärarchiv avr-gcc für Linux mit SHA-256
`bd8c37f6952a2130ac9ee32c53f6a660feb79bee8353c8e289eb60fdcefed91e`.
Der Prüfer lädt keine Dateien und startet keine Firmware.

## Bestätigte Referenz für #3000 und #1436

| Gegenstand | Ergebnis |
|---|---|
| Host | 260 Kommandos, darunter alle 255 Python-Einstiege mit eigenen Protokollen |
| Quellen | 200 Übereinstimmungen zwischen Checkout, Inventar und erzeugtem Sketch |
| Abhängigkeitslisten aller vier Boards | 308 Arduino und 204 Native, jeweils mit Objektzuordnung |
| X44 gemeinsam | 51 Übersetzungseinheiten, 3.669 lokale Nennungen in derselben Reihenfolge, 196 verschiedene Projektdateien |
| X44 Native | 51 Objektprüfsummen, 1.045 externe Headernennungen aus 24 Dateien |
| X44 Bibliotheken | 75 Mitglieder aus vier Archiven, 4.123 Flashbytes und zwei statische SRAM-Bytes |
| Direkte Sprünge und Aufrufe im Maschinenprogramm | 24 explizite API-Stellen, 99 bibliotheksinterne und 1.341 weitere Stellen |
| 0044 Native | 14 Berichte, davon einer für X44 mit acht Profilen und je 80 Anhänge- und Wiederholungsfällen |

`ExtrusionCompensation.h` und `PrintLayers.h` kommen jeweils in 43
X44-Übersetzungseinheiten vor. `FastRoot98.h` wird nur von
`Motion.cpp` eingebunden. Für den verzögerten Nachschub werden
16 aktuelle Quellprüfsummen sowie 168 Manifest- und drei
Gegenbeispielprüfungen kontrolliert. Der zugehörige Bericht lässt
Ausführung auf AVR und eine allgemeine Vordergrunduntergrenze offen.

Die [0044-Zuordnung](consumers.md) bleibt erhalten. Der X44-Fall
prüft den Lookahead isoliert. Die gesteuerte lange Diagonale mit
529 Vorwärts- und 17 Rückpulsen liegt auf RF1000. Die Hostprüfung
der zwölf Advance-Stufen und der vier Queue-Kapazitäten bleibt
gesondert. Für die beiden Task0039-Tests ohne Ausgabe wird die
Identität ihrer Eingaben mit der [früheren Ausführung](../../solo_pair_consumers_3000.md)
verglichen. Die leeren Protokolle liefern selbst keine Messwerte.
Der Prüfer wertet nur die Bibliotheksanteile des Linkinventars aus.
Uhrprüfungen und lange Konturen laufen separat.

## Vergleich und Grenzen

Pro Board wird in den Compilerlisten ausschließlich das zufällige
temporäre Bauverzeichnis ersetzt. Der Vergleich verlangt danach
die Übereinstimmung aller 512 Listen einschließlich Zeilenumbrüchen,
Reihenfolge und Objektzielen. Die beiden Projektänderungen für
ECMP sind erforderlich. Die zusätzliche Änderung in `PrintLayers.h`
kennzeichnet die Generation mit Z-Hop-Korrektur durch `withHop=true`.
Die Liste `changedHostLogsRaw` umfasst auch abweichende Pfade,
Laufzeiten und Commitkennungen.

Für jeden Bauweg werden die Bibliotheksmitglieder aus Linkkarte,
Symbolen und Disassemblierung neu ermittelt und einschließlich
der Sprung- und Aufrufadressen gegen die jeweiligen Berichte geprüft.
Das temporäre Native-ZIP aus dem CI-internen Vergleich und das
veröffentlichte vollständige Native-ZIP haben getrennte Prüfsummen.
Über Generationen hinweg werden pro Mitglied Größen und Symbole
sowie die Anzahl jeder Kombination aus Aufrufer, Ziel und Art
des Sprungs oder Aufrufs verglichen. Nur die Nummern der GCC-Zusätze
`lto_priv`, `isra` und `constprop` dürfen wechseln. Eine Kollision
bei dieser Zuordnung bricht die Prüfung ab. Die Zahlen beschreiben
statische Stellen. Sie messen keine Aufrufhäufigkeiten.

Die Paketprüfung bestätigt die tatsächlichen 24 Header, vier
Archive und das Startobjekt aus dem Eingabebericht gegen die
jeweiligen Bytes im Originaltarball. Alle 75 Mitgliedsnamen
kommen je genau einmal im zugeordneten Archiv vor. Für die sieben
Abweichungen gegenüber den früher verglichenen Upstream-Quellen
gilt weiterhin der [Verteilungsstand](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/coordination/tasks/Task0039-distribution.md#vor-einer-verteilung).

Sieben Gegenproben unterhalb der ZIP-Prüfung verändern den
Hostaufruf, einen ADC-Fall, einen Wurzelheader, die beiden
Pulssummen bei gleichem Netto, die Boardkennung der Diagonale,
die Zahl der Ringprüfungen und den Flashbeitrag einer Bibliothek.
Alle wurden am Referenzpaar abgelehnt. `releaseProof=False`.

## Vollständiger Vergleich zu 137bd167

Eingaben für den Lauf mit Paketprüfung und `--candidate` sind
[137bd167](https://github.com/Nibbels/Repetier-Firmware/commit/137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3)
und die beiden folgenden Originale. Die Prüfsummen wurden beim
Abruf zusätzlich gegen GitHub kontrolliert.

| Archiv | ID | SHA-256 |
|---|---:|---|
| [Arduino #3003](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083604) | 18411340317 | `3dac854bfd8642159b767793d1b2a0063f144e2d002dfe22d7842721815db69a` |
| [Native #1439](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53159083509) | 18411415141 | `28df25934b4a5a5eb49fd27f35fb826e6ca476f13048c106884ff6849bc6439a` |

Alle 512 Abhängigkeitslisten stimmen mit der Referenz überein.
Geändert sind im erzeugten Sketch nur ExtrusionCompensation.h
und StepExecutor.cpp. 19 Hostprotokolle unterscheiden sich vor der
Auswertung einzelner Felder. Auf beiden Generationen bestätigen
sich je 24 Header, 75 Bibliotheksmitglieder, alle 1.464 direkten
Stellen nach Aufrufer, Ziel und Art sowie der X44-Umfang der
0044-Berichte. Sieben Gegenproben pro Generation abgewiesen.
#1439 ist grün. #3003 bricht erst nach dem hier verwendeten
Teil der Ausführung ab. Die Prüfung deckt keine später fehlenden
Berichte ab.

## Aktuelles Programm f37aed6b

Die [neuen Eingaben](STATUS.md#für-d--programm-und-archivpaar-f37aed6b)
#3006 und #1442 bestehen denselben Vergleich zu #3000 und #1436.
Der erste Durchlauf des Prüfers erwartete im neuen Protokoll nur
drei ADS-Grenzen. Der Prüfer bindet die vollständige erste Zeile
nun an den SHA-256 des zugehörigen Tests. Für den neuen X-Pfad
muss auch +119 ausgewiesen sein. Beide Seiten bestehen den
gesamten Lauf einschließlich Paketprüfung.

Geändert sind fünf eingebundene Firmwaredateien für ECMP,
Schichterkennung und Übergang am Ausblendende. 512 unveränderte
Abhängigkeitslisten und 75 Bibliotheksmitglieder. Für die
1.464 direkten Stellen berücksichtigt der Vergleich die gemeinsam
genutzte Berechnung des Ausblendendes. 22 Hostprotokolle weichen
vor der Auswertung ab. Das P0-Ergebnis des mitgelieferten Prüfers
ist separat zu behandeln.
