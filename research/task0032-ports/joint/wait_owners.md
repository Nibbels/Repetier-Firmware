# X44 · Welche Timer1-Wege E unverändert lassen

**Bei einer echten Z-Warteentscheidung ist die Belegung der Queue
für den Timer1-Ablauf bedeutungslos.** Das gilt auch beim reinen
Zwischenvergleich. Der aktive Bewegungszeiger muss null bleiben.
Bei leerer Queue darf die Korrektur kleiner sein. Dann kann auf dem
Leerlaufweg der Zähler für das Entspannen von Advance sinken.
Bei bereits freigegebenem Vorhalt bleibt der E-Auftrag unverändert.

## Was die verknüpften Programme tun

Der [Prüfer](wait_owners.py) beginnt am Vektoreintritt und benutzt
die [Bedingungen für den Leerlauf](../solo_adc_idle.md) und die
reguläre Timer1-Auswahl. Keine Heizfristverletzung, kein Stopp,
kein Direktauftrag, keine Pause, kein aktiver Platz. Im Leerlauf
gilt Vorhalt null. Die Tabelle zählt Zustände einschließlich der
Rücksprungadressen sowie verschiedene Befehlsadressen. Die Mengen
überlappen.

| Timer1 | Zustände | Adressen | Queue neben dem aktiven Zeiger | Zugriff auf ExtrusionOutput |
|---|---:|---:|---|---|
| Regulär, bei Freigabe zur Übernahme leer | 1.218 | 977 | Belegung lesen | Zähler lesen und ggf. senken, Vorhalt prüfen |
| Darin tatsächlich wartend | 1.189 | 948 | Keiner | Keiner |
| Zwischenvergleich | 1.061 | 869 | Keiner | Keiner |

Für die zweite Zeile werden nur die Vorgänger von `0xecd6` und
die Nachfolger der genommenen Kante nach `0xecda` verwendet. Der
einzige Test auf Belegung bei `0xebec` liegt außerhalb beider
Mengen. Damit ist die angenommene Null am späteren Belegungstest
für diese Zeile entbehrlich. Auch kein Zugriff auf einen Queue-Platz
oder einen der beiden Indizes kommt vor. Register, aktive Zeiger,
übrige Speicherwerte und Ereignisse müssen für einen Vergleich
zweier Aufrufe übereinstimmen. Der Graph enthält keine indirekten
Datenzugriffe auf den betrachteten Timer1-Wegen. Push und Pop
erfordern wie bisher einen intakten, getrennten Stack.

Die erste Zeile schließt *beide* Zweige des Entspannungszählers ein.
Allein `0xec08` schreibt dessen Byte. Würde der Test bei `0xed04`
einen Vorhalt ungleich null sehen, wäre der Aufruf von
`setLeadSteps(0)` bei `0xed0a` möglich. Diese Zeile gilt dann
nicht. Die [letzte stationäre Übergabe](wait_return.md) veröffentlicht
bei regulär aktivem Advance zuvor den Wert null.

## Verschachtelte Interrupts

Aus dem Programmcode aller vier Bilder prüft die [Objektanalyse](../solo_irq_objects.py)
die Zeigerziele der fünf regulären Dienste erneut. Zusammen mit den
direkten Schreibzugriffen bleiben Queue und Vorhalt geschützt.
Nur COMPA schreibt im betrachteten E-Zustand Saldo, Restzeit,
Richtung und die Freigabe in TIMSK0. Seine beiden indirekten
Schreibstellen `0xda46` und `0xda48` zeigen auf die beiden
Saldobytes. Das ist der [physische E-Dienst](wait_reverse.md).
Die übrigen vier Dienste ändern keines dieser Felder. Es gelten
die geprüften Objektgrenzen, gültige Indizes und die Bedingungen
für reguläre, nichtterminale Dienste. Der Prüfer schließt Eingriffe
im Vordergrund zwischen den Aufrufen nicht allein aus.

Damit gelten die [Zeitgrenzen für echte Z-Warteaufrufe](wait_junction.md)
auch für eine leere Queue, sofern jeder betrachtete reguläre Aufruf
tatsächlich wartet und **alle übrigen Voraussetzungen** erhalten
bleiben. Dazu gehören die Grenze der Vordergrundlücken und die
autonome E-Uhr. Die Aussage erlaubt keine Übernahme eines
ausführbaren neuen Eintrags auf dem Leerlaufweg.

## Nachprüfung

Mit den [vier Referenzeingaben](../solo_auto.md#wiederholen) und
aktiven Assertions ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_owners_test
python3 -B joint/wait_owners.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Der [Test](wait_owners_test.py) umfasst geänderte Schreibziele und
I/O-Adressierung. Die gemeinsame Graphprüfung vergleicht 8.679
Adressen je Bild. SHA-256 der sortierten JSON-Zeile mit LF ist
`4524159bec0e6265f89322d331a883401366a4100725cac2d01c47abb273d2b4`.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
