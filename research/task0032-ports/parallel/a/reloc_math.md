# RF2000-X44 Solo, C27 und C28 im aktuellen Link

**Die exakte Perioden- und Wurzelrechnung bleibt erhalten.**
Beide X44-Programme aus [#3006 und #1442](reloc_speed.md) verwenden
dieselben Rechenwege wie die geprüften Programme aus
[Arduino #2995 und Native #1431](../../solo_math_pair.md).
Dort wurden alle 65.536 Teiler und alle 2.147.483.648 nichtnegativen
int32-Wurzeleingaben geprüft. Der neue Lauf prüft die Übertragbarkeit
und wiederholt die sieben synthetischen Profilpaare und die drei
gemeinsamen Extremfälle im AVR-Interpreter. Die Zeiten der früheren
vollständigen [20-mm-Fahrten](../../solo_ramp.md) gelten weiterhin nur
für deren alte Bilder und Eingaben.

## Warum der Zahlenbereich übertragbar ist

[Der Vergleich](reloc_math.py) bindet ELF, HEX, Symbole und Befehlszeilen
über die drei AVR-Werkzeuge. Das Original aus #2995 ist durch Archiv-
und ELF-Prüfsumme sowie den Hash der zusammenhängend gelesenen fünf
Routinen und drei Tabellen gebunden. Von deren 2.768 Bytes ändern sich
genau zwölf. Die 450 Befehle behalten ihre Breite und Reihenfolge.

| Adresse in beiden Bildern | Zweck der Änderung |
|---|---|
| `0x365d0` | C27 springt zum Dividierer bei `0xbad6` |
| `0xbafa` | Dieser ruft `__udivmodsi4` bei `0xcad4` auf |
| `0x2b63e` | C28 springt im schnellen Bereich nach `0x2ab38` |
| `0x2abac`, `0x2abae` | SUBI und SBCI addieren die neue Tabellenbasis `0x1c34` durch Abzug von `0xe3cc` |

Die Tabelleninhalte stimmen vollständig überein. Für die Wurzel liegt
der normalisierte Index zwischen 0 und 191. Alle drei aufeinanderfolgenden
LPM-Lesungen je Index liefern dieselben Bytes wie an der alten Basis
`0x18b5`. Der gesamte Bereich liegt unter 64 KiB. SUB setzt die
Rechenflags vor der nächsten Verzweigung neu, der Helfer verwendet
Z danach nicht weiter. Die drei absoluten Sprungziele sind dieselben
Routinen an anderen Adressen. Die relativen Ziele und alle übrigen
Befehle bleiben unverändert.

Die übertragene Aussage für C27 ist ⌈32.000.000 / d⌉ für positive
uint16-Teiler und die reservierte Null für d = 0. Die drei Bereiche
0–511, 512–8.191 und 8.192–65.535 kosten 33–658, 69–118 und 60–68
Takte. C28 liefert die abgerundete Wurzel für alle nichtnegativen
int32-Werte. Im schnellen Bereich von 2²⁴ einschließlich bis 2³⁰
ausschließlich sind es 152–185 Takte, sonst 292–325.

## Nutzer und Kosten

| Aufrufer | C27 | C28 |
|---|---|---|
| `MotionNumericDomain::limitRestProfileSpeed` | – | `0x28482` |
| `StepExecutor::armDirectStep` | `0x321b2` | `0x32102`, `0x3215a` |
| `StepExecutor::queuedRestPeriod` | `0x36652` | `0x3664a` |
| `StepExecutor::armQueuedEnergy` | `0x36864` | `0x368ca` |

Alle acht direkten Aufrufstellen behalten ihren Abstand zum Funktionsanfang.
Der Planer verwendet die Wurzel bei der Begrenzung aus dem Stillstand.
Ein direkter Aufruf von `PreparedDirectProfile::ceilEnergyPeriod` zur
Ratenberechnung ist kein Aufruf von C27. Der schnelle geometrische
Wurzelpfad FastRoot98 gehört ebenfalls zu einer anderen Rechnung.

Im Queue-Ausschnitt lädt die Addition die bisherige Rate weiterhin aus
`StepExecutor::stepClocks + 19`, jetzt an `0x6b3`. Bei stabiler alter
Rate p, positiver neuer Wurzel q und p + q ohne uint16-Überlauf gelten
für die beiden Aufrufe zusammen einschließlich CALL, RET und
Zwischenbefehlen höchstens 990 eigene Takte aufwärts und 987 abwärts.
Im Restdreieck mit Teiler q sind es 975. Die eingesetzten Werte
(p, q, x) sind (45, 126, 16.128), (109, 62, 3.968) und (0, 171, 29.583).
Ihre Erreichbarkeit auf einer Fahrt ist offen. Die Grenzen gelten nur
vom Wurzelaufruf bis hinter den Periodenaufruf auf diesen Queue-Pfaden.

Für alle [sieben Profilpaare](../../math27.md) stimmen die
Schrittzahlen, die beiden Taktbeträge und die Spitzen beider Richtungen
einzeln überein. Je Richtung sind es 8.884 Schritte, 572.167 Takte für
C27 und 1.517.929 für C28, bei höchstens 956 bzw. 944 gemeinsamen
Takten aufwärts und abwärts. Das umfasst die Helfer vom Eintritt bis
einschließlich RET. Endraten sind vorgegeben.

## Vollständiges 80-mm-Profil bei F5880

[Der Zusatzbeobachter](reloc_profile.py) erfasst auf der
[80-mm-Fahrt](reloc_speed.md) 17.081 Registerbeobachtungen vor und nach
den Aufrufen und bei der Periodenübernahme. Die Rohspur von Native #1442
stimmt bytegenau mit der zu #3006 geprüften Pilotspur überein.
Auch alle 17.081 Registerbeobachtungen stimmen mit dem gesonderten
Pilotlauf überein. [Die Prüfung](reloc_profile_check.py) rekonstruiert
für k = 0 bis 12.191 die Randraten aus der ganzzahligen Wurzel von
457.140 × min(k, 12.191 − k), begrenzt auf 14.939. Der Periodenteiler
ist die Summe zweier benachbarter Randraten. Die 12.191 Sollperioden
ergeben zusammen 14.114.208 Takte. Für jede Periode werden der
Rückgabewert oder die Wiederverwendung und die Zuordnung zum
Timer1-Aufruf geprüft. Die 11.212 Wiederverwendungen liegen ausschließlich
im konstanten Teil. Die fünf Gegenproben mit verfälschten Argumenten,
Ergebnissen und übernommener Periode wurden verworfen.

| Eigene Takte in Native #1442 | Anzahl | Min. | Max. | Summe |
|---|---:|---:|---:|---:|
| C27 mit CALL | 979 | 65 | 120 | 70.265 |
| C28 mit CALL | 976 | 176 | 324 | 189.612 |
| C28 und C27 mit beiden CALLs und Zwischenbefehlen | 976 | 253 | 456 | 271.385 |
| `armQueuedEnergy` vom Eintritt bis einschließlich RET | 979 | 350 | 895 | 557.379 |

Die Zeilen überlappen sich. Eingeschobene Dienste sind abgezogen.
Die vier Zeilen stimmen mit der früheren einteiligen 20-mm-Fahrt mit
E überein. Alle 9.143 zusätzlichen X-Schritte entfallen rechnerisch auf
weitere Perioden zu je 1.072 Takten. Die Anfahr- und Bremsrampen
haben hier dieselben Randraten.

Von der Auswahl für die erste Periodenvorbereitung bei 121.376.721 bis
zum letzten X-RETI bei 144.357.040 laufen 12.192 Timer1-Aufrufe.
Von 22.980.319 Takten gehören 15.564.482 Timer1 selbst, 2.178.752
anderen Interrupts und 5.237.085 dem Vordergrund. Allein die Timer1-
Eigenzeit übersteigt die Sollperiodensumme um 1.450.274 Takte. Der
gesamte Aufwand von `armQueuedEnergy` ist kleiner als diese Differenz.
Für die Geschwindigkeit im konstanten Teil gilt weiterhin der getrennte
Vergleich zwischen den mittleren X-Flanken. Die vorliegende Rechnung
ist keine allgemeine Laufzeitgrenze für einen Bewegungsauftrag.

| Kontrolle | SHA-256 |
|---|---|
| Fünf Routinen und drei Tabellen je Bauweg | `8a6e13e91b627d7c98b3ba54b766e0bec47e59a5a1170e3b3b1fc2cc1b083838` |
| Ausgabe von reloc_math.py mit LF | `cc1ab8e19de0b36bd4f30306c4c9d082475b70631c95190749ca8a7e9abbb064` |
| Native Registerspur einschließlich ELF und Rohspurbezug | `335aa01b2c73502ee736f6db5360506a91d746cfbcff088266b28516326db8e6` |
| Registerereignisse als kompaktes JSON ohne LF | `0ab29484547ce7d3e2aa96379720a28c6ac54a2b8558f2a4a226d25db7ddfe9a` |
| Ausgabe von reloc_profile_check.py mit LF | `d2140c51ac7e36d0ce395ffa846d002d77fecd830f11aecca31713e3d0fd2058` |

## Wiederholung

Wie bei der [80-mm-Fahrt](reloc_speed.md), mit `OLD` für das Original
#2995. Der erste Lauf verwendet die beiden Originalarchive zum
getesteten Commit. Der zweite ersetzt den nativen Fahrtaufruf dort
und erzeugt zusätzlich die Beobachtungen in `native.profile`.

```sh
set -eu
export PYTHONPATH="$PWD/parallel/a:$PWD${PYTHONPATH:+:$PYTHONPATH}"
python3 -B parallel/a/reloc_math.py "$OLD" "$OBJDUMP" "$A" "$N" --pins "$BUILD" "$ASHA" "$NSHA"
pypy3 -B parallel/a/reloc_profile.py "$FW" "$BASE" "$ORIGINAL" "$OBJDUMP" "$A" "$N" "$out/native" --pins "$BUILD" "$ASHA" "$NSHA"
python3 -B parallel/a/reloc_profile_check.py "$out/native" "$N" "$OBJDUMP" --pins "$BUILD" "$ASHA" "$NSHA"
```

Für den lokalen Pilot nimmt der erste Prüfer das X44-Verzeichnis statt
beider Archive. Die Fahrt erhält #3000 und das X44-Verzeichnis, der
letzte Prüfer die Pilotspur und dasselbe Verzeichnis. In allen drei
Aufrufen ersetzt `--pilot` die Option `--pins` samt ihren Werten.
Keine Hardwaremessung oder Freigabe. Rohdaten bleiben außerhalb von Git.
