# Solo X44 · Letzte Lesezugriffe für Messkurven und Profilversatz

[Der Prüfer](solo_auto_tracexz.py) ergänzt die [Prüfung der jüngsten
Messwerte](solo_auto_profilexz.md) und ordnet **zehn weitere
Lesestellen** je Bild zu.

## Vier Messwertzugriffe

Die Funktionen `x` und `rawY` lesen rückwärts ab dem letzten Messpunkt.
Für n Messpunkte und Index i ist die Wortbasis
`0x972 + 4*(n-1-i)`. Das zweite Wort beginnt zwei Bytes später.
Der Prüfer verfolgt alle acht Aufrufe von `x` und alle fünf von
`rawY`. Bei der Regression verlangen beide Schleifen ausdrücklich
einen Index unter n. Die vollständigen Durchläufe beginnen bei null
und enden bei Gleichheit.

Die Kurvenanpassung beginnt erst bei fünf bis 24 Punkten. Nur
`beginFit` setzt Status 8 und zuvor die Phase auf null.
Jede Rücksetzung des Zählers setzt auch den Status zurück.
Ein neuer Messpunkt setzt Status null voraus. Während der Anpassung
bleibt n damit konstant. In Phase eins startet der Trennindex bei
zwei und es werden dieser Index sowie sein Vorgänger gelesen.
In Phase zwei startet er bei eins. Beide Phasen wechseln beim
Erreichen von n−2. Das zweite Inkrement speichert den Endwert bereits
vor dem Vergleich. Erst der nachfolgende Phasenwechsel verhindert
einen weiteren Zugriff mit diesem Wert. Die Auswertung durchläuft
die Indexfolgen für alle zwanzig zulässigen Anzahlen.

## Fünf Zugriffe auf den Profilversatz

Die Rückverfolgung folgt dem Argument über Registerkopien, Aufrufe
und einen Endsprung bis zum statischen Objekt oder zum Stackrahmen
des Aufrufers. Sie verwendet die Adressrechnung der [Y-Prüfung](solo_qual_bed.py)
und behält zusätzlich die tatsächliche Lage des Achtbytefelds.
Bei `combinedFine` liefern 29 Pfade die Ursprünge für die vier
Lesezugriffe ab Byte vier. Beim Veröffentlichen bleiben zehn dieser
Pfade für die Kopierschleife über acht Bytes.

## Ein gemeinsamer Leser für vier Bytes

Der Maschinenbefehl bei `0x6aae` gehört zum Profil und zum
Ereignisspeicher. Drei Stellen verarbeiten den lokalen Profilkopf
bei Y+65. Sieben weitere Stellen lesen die Ereignisseite ab `0x1723`.
Ihre letzten beiden Zählerpaare beginnen bei den Versätzen 40 und
48. Die zweite Hälfte des letzten Paars reicht genau bis einschließlich
Seitenbyte 55.

## Nachprüfung und Grenzen

```sh
python3 -IB fw/research/task0032-ports/solo_auto_inventory.py --pending 2995.zip 1431.zip 3000.zip 1436.zip
```

Je Bild müssen 20 Gegenproben scheitern. Die Aussagen gelten für
die geprüften Befehlsfolgen und unter den bisherigen Voraussetzungen
zu Interrupts, Aufrufregeln, Objektgrenzen, Gültigkeitsdauer und
fehlenden fremden Änderungen über indirekte Zeiger. Die Zielmengen
belegen weder die Güte der Kurvenanpassung noch eine Druckfreigabe.
