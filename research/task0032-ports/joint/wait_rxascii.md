# X44 · Welche Bewegungen die 64 ASCII-Bytes nach G28 begleiten können

**Bis zum Ende von N14 und weitere 47.523 Takte bleibt Timer1 vor
der ersten regulären Z- oder X-Bewegung.** Z-Korrekturen dürfen in
diesem Zeitraum laufen. Bis 1.279 Takte nach dem letzten Byte kann
höchstens einer der vier Warteeinträge aus der Queue ausscheiden.
Der längere Nachlauf erlaubt höchstens drei.

Der [Prüfer](wait_rxascii.py) grenzt damit die möglichen Timer1-Pfade
für die [Empfangsrechnung](wait_activeend.md) ein. Beide Nachläufe
sind gewählte Zeitfenster. Ob der Empfänger darin rechtzeitig liest,
bleibt gesondert nachzuweisen.

## Beginn am äußeren Schleifenkopf

Arduino #2995, [Referenzhost](wait_activeascii_host.md) und
[regulärer Dispatcher](wait_activedirect.md). Bis zur untersuchten
Stelle intakter Empfang in Reihenfolge, gültige Objekte, Register,
Stapel, Rückkehradressen und exklusive Schreiber. Die [ASCII-Prüfung](wait_activeascii.md)
gilt für die dekodierten Felder. Bei der Suche nach einem ersten
Ausfall wird die korrekte Verarbeitung nur für das vorangehende
Präfix benötigt.

Das einzige G28 muss zum Schleifenkopf zurückgekehrt sein. Der
[Aufruf bei `0x364c2`](wait_activehome.md) erreicht diesen Kopf
weder selbst noch in seinen Unteraufrufen. Auf die Rückkehr folgt
das Entfernen bei `0x364c6`. Der Host verlangt einen gezählten
Aufruf und zwei passende Besuche mit mehr als 240.000 Takten Abstand.
Für die folgende Rechnung wird eine erfolgreiche Referenzfahrt
vorausgesetzt, ohne verbliebene direkte Bewegung oder belegte
Bewegungsqueue. Der Aufrufzähler allein belegt den Erfolg nicht.

| Zeile | Index des LF ab null | Frühestes Ende ab Freigabe in Takten |
|---|---:|---:|
| M104 S210 | 9 | 15.760 |
| M105 | 14 | 18.960 |
| G1 Z0.2 F300 | 27 | 27.280 |
| G1 X9.4 F5880 | 41 | 36.240 |
| M400 | 46 | 39.440 |
| M114 | 51 | 42.640 |
| N14 M110*22 | 63 | 50.320 |

Die tatsächlichen Byteenden liegen im Referenzsender jeweils genau
640 Takte auseinander. Alle 57 Bytes vor dem jeweiligen LF durchlaufen
im verknüpften Empfänger erneut die Prüfung für offene Präfixe.
Damit ist der früheste Zeitpunkt für die erste G1-Veröffentlichung
das Ende von Byte 27. Die Verarbeitung selbst darf beliebig lange
dauern. Die Eingabe von N15 beginnt erst später.

## Vier Warteeinträge vor dem ersten G1

Ab Initialisierung keine ältere optimierte Fahrt, kein fremder
Produzent, keine Bedienaktion, kein Scan, keine Pause, kein direkter
Auftrag und kein Stopp. Terminal null, keine Bremsphase 7 oder 8,
kein Verlust der Heizfreigabe durch Fristablauf. Es gelten die
[Queue-Bedingungen](wait_occupancy.py) und die regulären
[Timer1-Pfade](wait_activecharge.md).

* Der Aufruf aus G28 bei `0x13bf8` setzt `pathOptimize` auf null.
  Die Referenzbewegungen warten jeweils auf das Ende. Das erste
  reguläre G1 setzt es bei `0x34616` auf eins. Der andere optimierte
  Aufruf bei `0x3187a` und die Aufgabenveröffentlichung bei `0xb930`
  bleiben im Profil unerreichbar.
* `relaxTicks_` beginnt bei null. Nur der optimierte Pfad schreibt
  bei `0x23114` den Wert 70. Timer1 vermindert den Wert bei
  `0xec08` nur nach einer Probe ungleich null. Beim ersten tatsächlich
  zugelassenen G1 sind Queue und Wartezähler daher leer. Die Abfragen
  ab `0x22664` reservieren vier Plätze vor der Bewegung.
* `0x22ed6` veröffentlicht nacheinander vier Einträge mit
  `FLAG_WARMUP`, ohne Aufgabe und mit den Schwellen 3, 2, 1, 0.
  Die Queue arbeitet sie in Reihenfolge ab. Bei zu geringer Belegung
  gibt Timer1 den vorderen Eintrag zur späteren Wiederholung frei.
  Beim Ausscheiden ruft er `0x31464` auf und liefert ab `0x31468`
  **100.000** an den langen Timerpfad. Die aktive Adresse ist nach
  jedem der beiden Ausgänge wieder null.

Der Prüfer führt diese Abschnitte des verknüpften Programms für alle
40 Ringanfänge aus, auch bei nur teilweise veröffentlichten Einträgen.
Die 440 Fälle enthalten die Gegenproben mit ausgeschalteter Optimierung,
positivem Wartezähler oder belegter Queue. Zwischen den geprüften
Abschnitten gelten die Initialisierung und die Eigentümerschaft der
lokalen Variablen aus den 200 gebundenen Quelldateien.

## Mindestabstand trotz offener Z-Korrektur

Es gelten die [Timer1-Bedingungen](wait_resume.md) mit CTC, einem
Zählerschritt je CPU-Takt, inklusivem TOP, unverdecktem Vergleichsflag
und gültiger Übernahme des 16-Bit-Vergleichswerts. Kein fremder
Zählerschreibzugriff, kein Löschen des Rests durch Verwerfen der
Queue bei `0x2741c`. Timer1 sperrt sich selbst.

Sei R die Zahl verbleibender Takte einschließlich des letzten
Zählerschritts. Beim Ausscheiden eines Warteeintrags ist R = 100.001.
Den ersten programmierten Abschnitt schreiben wir vollständig gut,
auch wenn er schon vor der Veröffentlichung begonnen hatte.
Der längste mögliche Abschnitt umfasst 65.536 Takte. Damit verbleiben
mindestens **34.465 Takte**.

Ein positiver Rest führt bei `0xe7c4` zum Korrekturdienst und über
`0xe7f8` mit R − 1 wieder zur langen Programmierung. Bei gesetztem
Flag nach dem Schreiben von OCR1A bleibt R vollständig stehen.
Sonst wird der neue Rest `max(0, R − (TOP + 1))`. Bis zum nächsten
Timer1 kann dann frühestens nach TOP + 1 Takten ab dem auslösenden
Vergleich ein neues Ereignis auftreten. Auch ein weiterer Vergleich
während des Aufrufs hätte das Flag gesetzt. Die so verrechneten
Intervalle zwischen aufeinanderfolgenden Ereignissen überlappen sich
nicht. Eine verspätete Auswahl oder eine Unterteilung für die
Z-Korrektur verkürzt die Gesamtdauer nicht.

Ab dem ersten möglichen G1 bleiben 23.040 Takte bis zum letzten LF.
Für eine Spanne t ab diesem G1 können höchstens
`1 + ⌊t / 34.465⌋` Warteeinträge ausscheiden. Die erste Rücknahme
wird dabei sofort erlaubt.

| Nachlauf ab LF | Spanne t | Höchstens ausgeschieden |
|---|---:|---:|
| 1.279 | 24.319 | 1 |
| 11.424 | 34.464 | 1 |
| 47.523 | 70.563 | 3 |

Die nominalen 256 Z-Schritte und die nachfolgenden 1.432 X-Schritte
sind in allen drei Fenstern ausgeschlossen. Falls mindestens ein G1
regulär veröffentlicht wurde, kann M400 zwar aufgerufen werden, aber
die Abfrage bei `0x9fe6` findet weiterhin eine belegte Queue. Unter den
genannten Bedingungen erreicht M114 dann keinen eigenen Aufruf.
Eine bereits empfangene Zeile darf noch im Ring oder in der
Befehlsqueue liegen. N14 wird vom Parser selbst behandelt.

## Verbleibende Dienste

Aus dem [Graphen mit Aufrufkontext](wait_activeamort.md) mit 22.101
Zuständen bleiben unter `GATES` 1.943, für reine Fortsetzungen 1.083.
Beide Mengen enthalten den Korrekturpfad bei `0x3109e` und den
langen Vergleichspfad bei `0xe802`. Keine enthält die Schrittmarken
`0x294b2`, `0x2d968` oder die COMPA-Freigabe `0x2ee72`.

Für die Aussage zur E-Uhr gelten zusätzlich leere E- und Advance-Salden
und gesperrtes OCIE0A am Übergang. Der Vordergrund erreicht den
Startpfad nur über `drain()`. Bei beiden Salden null bleibt die
Freigabe aus. Der Leerlauf findet keinen Vorhalt zum Zurücknehmen.
Ein fremder Vorhalt öffnet im Gegentest wieder einen Weg zur Freigabe.
Somit braucht dieses Fenster unter diesen Voraussetzungen keine
Abstandsschätzung für wiederholte E-Dienste.

M104 kann bereits nach Byte 9 einen positiven Hotend-Sollwert setzen.
Die Rechnung lässt Heizleistung und Temperaturdienste ausdrücklich zu.
Die [Bettanforderung](wait_activedirect.md) bleibt im dortigen Profil null.

## Beobachtung und Nachprüfung

In den vier [gebundenen Simulationen](wait_actual.py) liegt die Freigabe
bei 114.628.895, der Aufruf von M104 bei 114.659.172 und das letzte LF
bei 114.679.215. M105 folgt erst nach diesem LF und dem kurzen Nachlauf.
Zwischen dem ersten Byteende und LF + 1.279 ist genau ein positiver
Z-Korrekturimpuls sichtbar, ab 114.674.274. Der erste Heizvergleich
wird bei 116.062.649 programmiert. Der größte Abstand vom Byteende
zum Lesen beträgt hier 948 Takte. Diese Beobachtungen dienen der
Gegenkontrolle und gehen nicht in die Schranke ein.

Ab `research/task0032-ports` mit aktiven Assertions, NetworkX 3.4.2,
Quellstand `1b16d032` und den vier Dateien `pause-*.json`.

```sh
python3 -B -m unittest joint.wait_rxascii_test joint.wait_activeascii_host_test joint.wait_activeascii_test
python3 -B joint/wait_rxascii.py "$W/source" "$W/2995.zip" "$W/Csrc" "$W/traces" | tail -1 | sha256sum
```

Der Prüfer verwirft zehn Operandänderungen und prüft 144 vorbereitete
Vergleichsabschlüsse am Bild. Die [Tests](wait_rxascii_test.py) prüfen
alle 65.536 TOP-Werte und die strikten Zeitgrenzen.
SHA-256 der letzten Zeile samt Kennung und LF
`f66fdf90f25ddceba8fbf70b0d67d3a0a70dab7cad0f41ab89cb99ad8e142fa6`.
Keine Freigabe für einen Hardwareversuch.
