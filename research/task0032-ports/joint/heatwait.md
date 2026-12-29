# X44 · Welche Heizfehler bei belegter Queue übrig bleiben

Für das [letzte Fehlerpaar](booking.md) `0x2d216 × 0x27812` scheiden
M109 und M190 als Ursache der langen Abschaltung aus. **M116 bleibt
möglich, wenn zwischen zwei Beobachtungen ein Heizkanal als Teilnehmer
wegfällt.** Ein solcher Ablauf ist bisher weder nachgewiesen noch
allgemein ausgeschlossen. Ein Wechsel zwischen zwei aktiven Sollwerten
allein reicht nicht.

Der [Prüfer](heatwait.py) verwendet Arduino #2995, die reguläre
Timer1-Fahrt, gültige Queue-Einträge und die bisherigen Bedingungen für
Register, Stack, Interrupts und die Besitzer der Objekte. Der
Vordergrund läuft bis einschließlich der Entscheidung ohne Neustart.
Indirekte Zugriffe erreichen nur die vorgesehenen Objekte. Bei
`0x2d216` muss der alte Timer1 an `0xebec` einen positiven Queue-Zähler
lesen. Die Aussage lässt sich nicht pauschal auf `0xec26` übertragen.

## M109 und M190

Die beiden Wege zur gemeinsamen Fehlerstelle `0xbf26` erfordern
erfolgreiches Warten ab `0x9f90`. Vor der Rückkehr hat der Vordergrund
unter Sperre eine leere Queue beobachtet. Eine unmittelbar abgelehnte
Temperaturanforderung kann danach keine Fahrt eintragen.

Im längeren Temperaturwarten ab `0x2ddaa` können Bedienung und Scan
über `0x13bf8` nochmals eine relative Bewegung auslösen. Angenommen,
der Zähler sei beim späteren Timer1 positiv. Dann bleibt er nach der
**letzten** Veröffentlichung bei `0x17076` durchgehend positiv. Nur der
Vordergrund kann erhöhen. Auch bei verschachtelten Aufrufen gilt dann
folgende Folge.

1. Zur langen Abschaltung verlangt `0x27850` das Terminalbyte null und
   `0x27858` eine Druckphase unter 7. Im untersuchten Abschnitt setzen
   alle Terminalschreiber einen Wert größer null. Den gesperrten
   Phasenbereich kann man bei belegter Queue nicht verlassen. Die zwei
   niedrigen Schreibstellen verlangen zuvor Phase 1 oder eine leere Queue.
2. Ohne Terminalfehler führen beide Eintragsstellen `0x22ed6` und
   `0x23292` bei Rückkehr zum Planerergebnis 2. Die relative Bewegung
   muss über `0x13c22` erneut auf die Queue warten.
3. Mit den dortigen Nullargumenten und ohne Terminal- oder Phasensperre
   kann diese Wartefunktion nur nach einer leeren Queue zurückkehren.
   Damit widerspricht eine letzte Veröffentlichung der angenommenen
   Belegung. Ein Abbruch der äußeren Fehlerprüfung ohne Abschaltung
   bleibt in der [Zeitrechnung](faults.md) enthalten.

## M116

M116 hat keine entsprechende Wartebedingung beim Eintritt. Dasselbe
Argument schließt eine Nachfüllung im letzten periodischen Dienst
zwischen den Beobachtungen aus. Der Ausgang `0xbfac` verlangt
`alt & ~neu != 0`. Bei Bit 0 für das Hotend und Bit 1 für das Bett
bleiben von 16 Kombinationen genau sieben übrig.

| Vorher | Nachher |
|---|---|
| Nur Hotend | Keiner oder nur Bett |
| Nur Bett | Keiner oder nur Hotend |
| Beide | Keiner, nur Hotend oder nur Bett |

Die Schwelle liegt bei 33 °C Solltemperatur. Messwertalter und
Temperaturtoleranz können allein keinen Teilnehmer entfernen.
Im letzten Dienst entfallen Inaktivität wegen leerer Queue,
Verwerfen der Queue bei Drucküberschreitung und ein Stop mit
gesperrter Druckphase. Der Graph enthält weiterhin Sollwertzugriffe
aus Bedienung, Scan, Pausenabsenkung, gemeinsamer Abschaltung und
den Prüfungen auf ungültige Vorgaben. Die Gegenproben öffnen jeden
dieser Wege einzeln. Eine syntaktische Verbindung zum Schreiber
garantiert weder eine Änderung noch eine gleichzeitig mögliche Fahrt.

Bei erhaltener Teilnehmermenge genügen damit für eine volle Abschaltung
die [719 Takte](faults.md) für die beiden anderen Fehlerklassen. Unter
den übrigen Bedingungen für den [ersten wartenden TX](booking.md)
genügt das auch bei 386 Takten altem Timer1-Rest. Bei Teilnehmerverlust
bleiben die bisherigen Grenzen für Heiztastgrade oder Z-Alter gültig.
Keine Aussage über spätere Empfangsfolgen oder eine Freigabe.

Aus `research/task0032-ports` mit aktiven Assertions ausführen.

```sh
python3 -B joint/heatwait.py /pfad/1b16d032 /pfad/2995.zip
```
