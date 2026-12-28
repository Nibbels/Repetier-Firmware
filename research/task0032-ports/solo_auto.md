# Task0032 · Automatische Prüfung der ersten RX-Folge auf X44

[Der gemeinsame Lauf](solo_auto_run.py) prüft zwölf Modelle. Für jede noch
offene Kombination aus alter Timer1-Rückkehrstelle und unterbrochenem
Vordergrund verfolgt er die relevanten Timerphasen. Die Rechnung endet
an der ersten Empfangslücke. Eine fehlende obere Schranke ist kein
beobachteter Byteverlust. Ein bestandener Fall sagt nichts über einen
neuen Firmwarestand mit anderen Voraussetzungen aus.

## Gemeinsamer Nachweis und verbleibende Fälle

Die automatische Rechnung umfasst die beiden Modellklassen, beide
TX-Laufzeiten und drei Zeitvorgaben für COMPA. Dazu kommt in allen
zwölf Varianten der getrennte Fall mit einer nachgewiesenen
[Z-Schwelle ab 15](solo_auto_zlimit.md). Bei fehlendem Nachweis gilt
immer die Spalte ohne Z-Bedingung. Die folgenden Zeilen lassen den
ersten COMPA sofort zu.

| Modell | TX höchstens | Offene Paare | Offene Kombinationen aus Paar und Phase | Paare bei Z-Schwelle ab 15 |
|---|---:|---:|---:|---:|
| Breit | 74 | 328 | 2.499.608 | 328 |
| Breit | 84 | 348 | 2.667.918 | 342 |
| Fortgesetzte Fahrt | 74 | 249 | 1.962.016 | 247 |
| Fortgesetzte Fahrt | 84 | 262 | 2.087.442 | 256 |

Vor dem ersten neuen Schritt waren im breiten Modell 380 Paare und
bei fortgesetzter Fahrt 295 Paare offen. Die vier früheren Abschlüsse
gegenüber 384 bzw. 299 sind darin schon enthalten. Die engeren Grenzen
beruhen auf der Trennung von [Reset](solo_auto_uart.md),
[Timer1-Wiedereintritt](solo_auto_reentry.md),
[Pause und Stopp](solo_auto_uart_pause.md), [Z-Warten](solo_auto_wait.md),
[Abbau des E-Vorhalts](solo_auto_uart_drain.md),
[Intervallwechsel](solo_auto_uart_clock.md),
[Widerruf](solo_auto_joint.md), [Rückkehr zur Kraftmessung](solo_auto_joint_ret.md),
[manueller Bewegung](solo_auto_guard.md) und [ADC-Proben](solo_auto_sample.md).
Die wiederholte Rechnung mit umgestellter Reihenfolge bzw. gesondertem
Schnitt der Phasenmengen verhindert eine doppelte Anrechnung.
Die [Wartezeitprüfung](solo_auto_cooldown.md) leitet für den festen
E-Takt nach vollständiger Initialisierung den autonomen Abstand her.

### Wie viele Zeitkurven müssen wir wirklich prüfen?

A und T bezeichnen hier die früheste Auswahl von Timer0 COMPA und
des folgenden Timer1 in CPU-Takten ab TX. Der 74er-Fall verlangt
einen freien TX-Marker. Für die fortgesetzte Fahrt mit TX bis 84
gibt es 262 offene Paare und
221 verschiedene Zeitkurven. Wenn dieselben Untergrenzen für A und T
für alle diese Einstiege nachgewiesen sind, bestimmt **ein einziges
Paar** alle gemeinsamen Grenzen, nämlich `0xec26 × 0xe438` beim
Z-Warten und Veröffentlichen einer Heizprobe.

| A frühestens | T frühestens | Höchstens so viele Takte seit dem letzten COMPA bei unverändertem autonomem Abstand von mindestens 2.470 |
|---:|---:|---:|
| 1.314 | 2.414 | 1.156 |
| 1.398 | 1.398 | 1.072 |
| 2.389 | 1.314 | 81 |
| 2.411 | 1.230 | 59 |

Die vier Zeilen sind Alternativen. Die letzte Spalte setzt insbesondere
keine zwischenzeitliche Neufreigabe voraus. Die Bedingungen können
auch einzeln je Paar erfüllt werden. Ein einzelner beobachteter
Einstieg mit 1.398 Takten belegt keine allgemeine Untergrenze.
Mit eigenen gemeinsamen Fristen je Timer1-Stelle bleiben 13 maßgebende
Kurven für zwölf Stellen.

Im breiten Fall mit TX bis 84 lassen sich 335 der 348 Paare mit
gemeinsamen Fristen von A ≥ 2.446 und T ≥ 1.337 abdecken. Maßgebend
sind `0xec26 × 0xe436` und `0x28454 × 0x27810`. Für die übrigen
13 reichen diese beiden Arten von Zeitbedingungen allein im Modell
nicht aus. Zwölf betreffen Fehler- und Abschaltpfade. Beim dreizehnten
Paar `0xec26 × 0xe438` hilft die zusätzlich belegte Z-Schwelle.
Mit dieser Bedingung genügen für die übrigen Paare A ≥ 2.446 und
T ≥ 1.331. Alle früheren Modellbedingungen bleiben bestehen.

[Die Gruppierung](solo_auto_dominance.py) vergleicht die Eckpunkte
aller Zeitkurven. Erfüllt jeder hinreichende Eckpunkt der ersten
Kurve mindestens einen Eckpunkt der zweiten, genügt bei gemeinsamen
Fristen die erste Kurve für beide. Der Gegencheck bildet an jedem
Änderungspunkt von A das Maximum der benötigten T-Grenzen aller
Paare. Er vergleicht die gekürzte mit der vollständigen Menge und
prüft die Nachbarn um einen Takt. Ein unabhängiger Test vergleicht
120 zufällig erzeugte Gruppen mit sämtlichen Gitterpunkten.
Die Ausgabe `timingGroups` trennt gemeinsame Fristen und Fristen je
Timer1-Stelle. `unresolved` bleibt in jeder Gruppe separat sichtbar.
Die Gruppierung entfernt keine Phase und verändert keinen Ausgangswert.

## Ein Aufruf für beide Bauwege

[Der gemeinsame Prüfer](solo_auto_verify.py) führt den RX-Lauf mit
Gegenprüfung, den [X/Z-Abgleich](solo_auto_inventory.py), die
E-Wartezeitprüfung, die strenge P0-Nachprüfung und den Native-Vergleich
mit zwei parallelen externen Prüfläufen aus. Er benutzt die vorhandenen
CI-Archive lokal. Der Prüfer ist ein Forschungswerkzeug, kein zusätzlicher
Push-Workflow. Beobachtungen an Hardware und Hostreaktionen gehören
nicht zur Ausgabe.

Für den unten beschriebenen Arbeitsordner werden zusätzlich die
saubere Integration `c48c392c0f0d8cd2fa074e57079126c48d5ed70c`
und das archivierte Native-ZIP #1431 benötigt. Für die Referenz
sind nur `2995.zip` und `1431.zip` nötig. Den zusätzlichen Abgleich
mit #3000 und #1436 ermöglichen die beiden gleichnamigen CI-Archive.
Die ZIPs bleiben unverändert. Die vorletzte und letzte Archivangabe
sind immer Arduino und Native derselben Revision.

## Wiederholen

Benötigt werden Python 3.12 mit NetworkX 3.4.2 und NumPy, Git, für den
[Kalibrierungstest](solo_auto_zlimit.md) auch ein C++11-Compiler sowie
zwei saubere Quellstände und das ursprüngliche Arduino-Archiv #2995.
Die folgenden Befehle beginnen im Verzeichnis dieses Dokuments.
Die Archive und Ausgaben liegen außerhalb des Repositories.

```sh
set -eu
W=/absoluter/pfad/zum/arbeitsverzeichnis
git worktree add --detach "$W/source" 1b16d0320fe91624862b47eaf07987b5c74c0f00
git worktree add --detach "$W/observer" 0e71ea8a15103c89ce9c47b9260db9541e0947a2
python3 -B solo_auto_run.py "$W/source" "$W/observer" "$W/2995.zip" "$W/cache" \
    --jobs 4 --verify --report "$W/pruefung.json"
python3 -B solo_auto_run.py "$W/source" "$W/observer" "$W/2995.zip" "$W/cache" \
    --jobs 4 --report "$W/wiederholung.json"
```


Für die kombinierte Prüfung im selben Arbeitsordner gelten folgende Aufrufe.

```sh
git worktree add --detach "$W/integration" c48c392c0f0d8cd2fa074e57079126c48d5ed70c
python3 -B solo_auto_verify.py "$W/source" "$W/observer" "$W/integration" "$W" "$W/cache" \
    "$W/2995.zip" "$W/1431.zip" --report "$W/referenz.json"
python3 -B solo_auto_verify.py "$W/source" "$W/observer" "$W/integration" "$W" "$W/cache" \
    "$W/3000.zip" "$W/1436.zip" --report "$W/vergleich.json"
```

Der kombinierte Lauf vergleicht alle 48 Einzelprüfungen namentlich.
Für die archivierte Referenz mit 260 Hostprotokollen gelten mindestens
414 Gegenproben. Bei den beiden geprüften neueren Archivpaaren mit
261 Protokollen sind es mindestens 417. Der Bauwegvergleich erwartet
seine sechs Gegenproben unabhängig davon. Die [Erweiterung der
Archivprüfung](solo_auto_transfer.md) betrifft nur die statische
X44-RX-Tabelle. Die Inventur verfolgt jedes X44-Programm separat und
vergleicht danach die vollständigen Zielmengen.

In `pendingXZ` stehen die verbleibenden Befehlsadressen getrennt nach
Schreib- und Lesezugriffen. Die Reihenfolge priorisiert Funktionen
mit vielen offenen Schreibstellen. Überlappende Symbole werden zusammen
als Beschriftung angegeben. Ein Symbol begründet keine Speicherzuordnung.
Von 3.897 X/Z-Stellen sind pro Programm 3.620 unter den angegebenen
Bedingungen zugeordnet. 30 Speicherungen und 247 Ladevorgänge bleiben
offen. Die [letzte Gruppe](solo_auto_finalxz.md) beschreibt die
Zuordnung für Ereignisspeicher, Druckmessung, Befehle und Regler.

Die wiederholte RX-Rechnung mit `--verify` dauerte lokal mit vier
Prozessen 31,9 Sekunden, bei vollständiger Neuberechnung 5 Minuten und 13 Sekunden.
Beide erzeugten denselben Bericht mit SHA-256
`48c172e4a3ea8f55f2bd995d650c44de706dc4476c43574bc8ef9f5b464f00d3`.
Die Messung betrifft die zwölf RX-Modelle einschließlich der separaten
Z-Varianten. Die Inventur, P0 und der Bauwegvergleich haben eigene
Laufzeiten. Die tatsächliche Dauer hängt von der Parallelbelastung ab.

Der erste RX-Aufruf erzeugt fehlende Zwischenstände. `--refresh` erzwingt
eine vollständige Neuberechnung. `--verify` ergänzt die unabhängigen
Vergleiche und den EEPROM-Test. Ein vorhandener Zwischenstand bleibt
dabei verwendbar. Für eine vollständige Gegenprüfung beide Optionen
kombinieren. `--jobs 1` rechnet ohne Prozesspool. Der Bericht wird erst
nach erfolgreicher Prüfung ersetzt. Nach einem Fehler bleibt eine
eventuelle frühere Datei auf ihrem **alten** Stand.

Optional prüft `--candidate "$W/2997.zip"` die Übertragung der
statischen Tabelle. Die [Eingabeprüfung](solo_auto_build.md) untersucht
alle 210 gelesenen Archiveinträge. Bei einer geänderten Datumsziffer
ist die zusätzliche [Prüfung des konkreten Bilds](solo_auto_transfer.md)
erforderlich. Andere Änderungen stoppen die Übertragung. Die Auswertung
der verschobenen Sprungziele hilft bei der Eingrenzung der Änderungen.
Sie gibt keine geänderte Funktion frei. Der Lauf überträgt weder einen
Druckverlauf noch eine Hardwarefreigabe. Die Prüfungen für Native,
Speicher, P0 und die übrigen Aufgaben behalten ihre eigenen Eingaben.

Für eine vorhandene rohe M205-Antwort kann `--m205 "$W/m205.txt"`
die Z-Bedingung prüfen. Der Bericht enthält beide Varianten auch dann,
wenn keine Messdaten vorliegen. Niemand muss dazu einen Drucker anschließen.

## Was für den nächsten Durchgang erhalten bleibt

[Der erste Zwischenstand](solo_auto_cache.py) bindet Commit-IDs,
Archiv, Skripte und Laufzeitversionen an die offenen Phasenmasken,
Taktgrenzen und Pfadprofile. Er enthält alle zwölf Fälle. Zwei
unabhängige vollständige Läufe ergaben für 5.804.129 unkomprimierte
Bytes denselben SHA-256-Wert
`3d1f0507c3aadaca6e7280d0d6b61e92e28348f55d2e678eca5a3a069a013693`.
Die komprimierte Datei belegt 55.177 Bytes.

[Der zweite Zwischenstand](solo_auto_audit.py) speichert die Änderungen
der Masken durch die [Reset-Trennung](solo_auto_uart.md) und den
[Timer1-Wiedereintritt](solo_auto_reentry.md). Zwei Berechnungen
ergaben für 455.037 Bytes
`f3f6d02bfea0a3b6d4a9f52a048e292ac99d9f19ee3ffabdc656fd3e7420354f`.
Jeder gelöschte Phasenwert muss zuvor offen gewesen sein. Ein geändertes
Bit, eine abgeschnittene Datei oder eine falsche Prüfsumme stoppt die
Wiederverwendung. Die Erzeugung kann keine neue Prüfsumme freigeben.
Ein leeres Arbeitsverzeichnis braucht wieder den ersten Lauf.

Die [Pfadtrennung](solo_auto_paths.py) behält bei 87 von 319 teuren
Vordergrundstellen mehrere Zeitverläufe, höchstens sechs je Stelle.
Wenn die eingestellte Breite überschritten wird, bildet sie wieder das
Maximum je Spalte. Die Betrachtung aller Alternativen allein schloss
nach den vorangegangenen Spezialprüfungen kein weiteres Paar.

## Zwei Zeitgrenzen pro Paar

Zeit null ist die Auswahl von TX. A bezeichnet die früheste Auswahl
von Timer0 COMPA, T die früheste Auswahl des nächsten Timer1 nach dem
alten RETI. Ein bereits gesetztes Flag zählt mit. Der Prüfer betrachtet
die 10.196 gemeinsamen Phasen der [bisherigen Rechnung](solo_tx_combined.md).
Er behält alle dort genannten Bedingungen zu regulären Aufrufen, E,
ADC, Speicher und gesperrten Interrupts bei. Für den endgültigen Reset
und andere Fehlereintritte fehlt weiterhin der eigene Zeitnachweis.

[Die Rechnung](solo_auto_frontier.py) merkt sich die erste Auswahl,
an der der neue Timer1 Zeit verbraucht. Sie erhält diesen Index auch
bei Abläufen, deren übrige Zeitgrenzen von einem anderen Weg übertroffen
werden. Trifft eine zu späte RX-Auswahl nach A bei spätestens `a` und
einem neuen Timer1 bei spätestens `t` auf, bleibt dieser Modellweg für
`A ≤ a` und `T ≤ t` offen. War einer der Dienste bis dahin entbehrlich,
bleibt seine Koordinate im gesamten Bereich bis 2.531 offen. Die letzte
erfolgreiche RX-Auswahl liegt wegen ihrer 82 eigenen Takte vor 2.478.

Die Vereinigung dieser Rechtecke über alle Wege und offenen Phasen
ergibt eine Treppe. Ihre Gegenseite liefert die kleinsten hinreichenden
Kombinationen im verwendeten Modell. Die Prüfung umfasst die strikte
Lesefrist `Auswahl + 33 < (n + 2) × 640` nach n bisherigen RX-Diensten
und das Ende vor Takt 2.560. Die unabhängige Kontrolle vergleicht für
jede Zeitfolge und COMPB-Lage die Masken der 210 Reihenfolgen mit der
Berechnung über verzweigte Präfixe. Das sind die Permutationen von
COMPA, COMPB, Überlauf und vier RX-Diensten.

Im Bericht hat `timerBounds.byPair` die Spalten Timer1-Adresse,
Vordergrundadresse, offene Phasen und hinreichende Paare aus A und T.
Eine leere Liste bedeutet, dass diese zwei zusätzlichen Annahmen im
Modell nicht genügen. `rows` zählt für jede A-Grenze die Paare ohne
weitere Bedingung, die mit einer T-Grenze, die verbleibenden Paare
und die größte verwendete T-Grenze. `allSufficient` gilt für alle Paare
gemeinsam. Die drei unterschiedlichen COMPA-Vorgaben starten jeweils
mit ihren eigenen früheren Prüfungen und daher verschiedenen Masken.

## Welche Verkürzung einen Unterschied machen würde

[Die Sensitivitätsrechnung](solo_auto_cost.py) verkürzt probeweise
jede betrachtete Rückkehr des alten Timer1 um denselben Betrag.
`minimumCut` nennt die erste ausreichende Verkürzung bis 100 Takte.
`null` bedeutet, dass 100 Takte im Versuch nicht genügen. Die Rechnung
verwendet die ursprünglichen Eintrittsprofile als Vergleichsbasis.
Ein hypothetischer Abzug verändert weder Firmware noch Restmenge.

Vor der Aufteilung der Resetwege blieben 380 Paare offen. Für 1, 5,
10, 25, 50 und 100 Takte weniger waren es rechnerisch 3, 14, 26, 47,
89 und 168 Paare weniger. Für jede der sieben Proben einschließlich
null Takte vergleicht `--verify` alle Einzelmasken mit dem bisherigen
Prüfer. Bei einem tatsächlich geänderten Rückweg sind der neue Code
und alle davon berührten Bedingungen erneut zu prüfen.
