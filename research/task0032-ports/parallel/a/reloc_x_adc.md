# X44 · N197 während E-Dienst und ADC-Veröffentlichung

**2.560 Startlagen, je 19 Bytes bis in den Empfangsring, kein
Verlust auf beiden Bildern.** Der engste beobachtete Abstand
zwischen der zweiten RX-Rückkehr und dem dritten möglichen
Byteende beträgt 53 CPU-Takte. Mit bedingten Obergrenzen für
die Timerdienste bleiben 21 Takte. Beide Zahlen beziehen sich
auf die nachstehenden Zeitlagen. Sie sind keine allgemeine
Reserve des Druckers.

## Abzweig aus steady

RF2000-X44 Solo, Arduino #3006 und Native #1442. Die jeweilige
ELF ist identisch mit #3007 bzw. #1443 auf 64cd6eef. Beide
Programme booten getrennt mit der V1-Folge steady. ok 192
endet bei 182876485. Mit fünf freigegebenen Paketen steht nun
N197 zur Verfügung. Vor dem ursprünglichen ersten Byteende
182877765 stimmen die Ereignisse mit der unveränderten
Vorgeschichte überein. Das zukünftige Paket wird zurückgehalten.
Die [Aufnahme](reloc_x_adc.py) führt das Programm dabei weiter aus.

Dadurch verschiebt sich bereits der Reglereintritt von 183301920
auf R = 183302275. Im Empfangsring liegen N193 bis N196. Ein
Kommando im FIFO, 40 Bewegungsplätze belegt, X = 5132, Y = 194,
Z = 1792 ohne ausstehende Korrektur, E netto 537, Saldo null,
Vorhalt sechs. Sender und RX-Hardware leer. Keine Startlage
ändert Register, Queue oder ausstehende Timerereignisse.

In der späten Kontrolle bei Paketstart 183450000 kommt bis
zur Rückkehr bei 183360130 kein neues Byte an. Nur aus diesem
Lauf kommen die beiden Heizbezugspunkte. In jeder Variante
werden alle Termine bis zum Ende [neu ausgeführt](reloc_x_adc_body.py).
Die vier Gruppen benutzen jeweils den angegebenen Paketstart
plus 0 bis 639 Takte. Das erste Byte endet weitere 640 Takte
später. In den letzten drei Gruppen liegt das zehnte Byteende
zwischen Bezugspunkt und Bezugspunkt plus 639.

| Bezugspunkt | Erster Start | Zweiergruppen | Bis UDR maximal | Bis zur freien RX-Hardware maximal |
|---|---:|---:|---:|---:|
| R | 183302275 | 122 | 763 | 896 |
| Heiz-CLI 183330541 | 183324141 | 0 | 576 | 625 |
| COMPB 42240 bei 183340544 | 183334144 | 495 | 1039 | 1227 |
| Bett-CLI 183359257 | 183352857 | 177 | 767 | 900 |

## Gemeinsame Uhr

Die [Paarprüfung](reloc_x_adc_check.py) verlangt Bytegleichheit
der beiden vollständigen Aufnahmen einschließlich sämtlicher
aufgezeichneter COMPA-Befehlsfolgen und des veröffentlichenden
COMPB. In jeder Lage wird ein Queue-Eintrag frei. Bis zum Ende
einschließlich des Nachlaufs erfolgen 19 oder 20 positive
X-Schritte, zwei neue E-Buchungen und drei positive E-Pulse.
Der E-Vorhalt steigt auf sieben. Flanken, Richtungen,
Saldo einschließlich Vorhalt und Nettoposition sind an den
Kontrollpunkten abgeglichen. In 808 Lagen liegt eine steigende
E-Flanke im Intervall von einem Byteende bis zur zugehörigen
RX-Rückkehr. In 509 Lagen liegt die ADC-Veröffentlichung in
einem solchen Intervall.

Der B-Dienst publiziert Kanalindex zwei 394 bis 569 Takte nach
seinem Flag. Der bei 183340480 fällige Überlauf kann vor oder
nach dieser Publikation bearbeitet werden. In 1.264 Fällen
steht daher 11455 statt 11456 im Zeitstempel. Der Prüfer gleicht
die Reihenfolge für jede Lage ab. Der simulierte Sensorwert
bleibt unverändert.

| Zeitgröße in CPU-Takten | Ergebnis |
|---|---:|
| COMPA bis Auswahl | ≤ 502 |
| COMPB und Überlauf bis Vektorbestätigung | ≤ 397 und ≤ 870 |
| Timer1 bis Auswahl und RETI | ≤ 313 und ≤ 5204 |
| Heiz-CLI und Bett-CLI ab R | 28266…34675 und 57802…63822 |
| WDR und Rückkehr ab R | 61868…66771 und 61883…66786 |
| Mindestabstand zu den alten Heizgrenzen bis zum jeweiligen Store | 1565398 und 1543669 |
| Mindestabstand zur alten Timer5-Grenze bis zum Ende des Nachlaufs | 1541531 |

Die alte Timer5-Probe bei 181711656 und die Heiztermine liegen
vor dem veränderten Empfang. Die Rechnung schreibt die neue
Timer5-Erneuerung nicht gut. Bei der Watchdog-Rückkehr sind
2.434 Pakete vollständig, 110 erst bis Byte 16 und 16 bis
Byte 17 gelesen. Die erneute Aufnahme reproduziert den gesamten
ersten Durchgang bis zu dieser Rückkehr. In 126 Lagen laufen
insgesamt 362 Bytes nach. Jede Lage reicht über das letzte
Byteende plus 1.280 Takte hinaus bis zu einem freien
Vordergrundpunkt. Die fünf Starts 183353419 bis 183353423
erreichen die Watchdog-Rückkehr mit einem seit 13 Takten
fälligen Timer1 während der letzten RX-Bedienung vor diesem
Schnitt. Er wird 15 Takte nach dem Flag ausgewählt und kehrt
im Nachlauf zurück. Der längste Nachlauf umfasst 2.861 Takte.

## Engste Gruppe

Bei Paketstart 183334698 endet Byte neun bei 183340458.
Timer1 läuft seit 183340409. Der Überlauf wird zuerst fällig,
COMPB hat bei der folgenden Auswahl Vorrang. Der ADC-Wert
wird bei 183340951 veröffentlicht. Es folgen der abschließende
COMPA ohne Puls und der Überlauf. Byte zehn endet bereits bei
183341098. UDR für Byte neun wird bei 183341497 gelesen.
Die beiden RX kehren bei 183341546 und 183341685 zurück.
Byte elf endet bei 183341738.

Die [Gruppenrechnung](reloc_stream.md) zählt 47.846 Intervalle
für 48.640 Byteenden. 794 Intervalle enthalten zwei RX.
In 649 Fällen ist beim ersten UDR-Zugriff bereits das zweite
Byte fällig, davon zwei Gleichstände. Für 287 Gruppen reicht
die gröbere Kombination aus 708 für B, 262 für A und 85 für
den Überlauf nicht zum Nachweis aus. In diesen 287 Gruppen
ist die übrige Arbeit U einschließlich Timer1 höchstens 348.

* Die vorige ADC-Publikation B42208 und selbst das späteste
  Ende von B42240 liegen innerhalb desselben Timer3-Umlaufs.
  Kein Heizrahmenbeginn, WDI, Tastendienst oder Fristablauf
  in B42240. Die tatsächliche Abfrage des Bauteillüfters
  liefert null. Der [Graphvergleich](reloc_x_prices.py) ergibt
  aus den [553 Takten](reloc_light.md) bei dieser zusätzlichen
  Bedingung 517. Ausgeführt werden hier 490.
* COMPA liest den leeren Saldo und deaktiviert sich bei
  0x2b36a. Der konkrete Befehlsweg kostet 145 Takte. Der
  Prüfer berechnet die Kosten jeder aufgezeichneten A-Folge
  aus beiden Programmen einschließlich Eintritt, JMP und
  RETI. Der Weg mit E-Puls benötigt 231 Takte.
* Im engsten Fall sind es beobachtet 348 + 164 + 490 + 145
  + 80 = 1227. Die bedingte Rechnung liefert 348 + 164 + 517
  + 145 + 85 = 1259. Alle 47.846 vollständigen Horizonte
  bleiben damit unter 1280.

U und die ausgewählten A-Wege sind an die konkrete Spur
gebunden. Ein anderer Start, andere Pausen zwischen Bytes,
ein laufender Bauteillüfter oder eine geänderte Auswahl
brauchen erneut passende Voraussetzungen. Die vier Bereiche
decken jeweils eine Bytezeit ab. Andere Positionen des Pakets
zum ADC-Termin und der Weg vom Ring bis zur Planerentscheidung
bleiben offen. Die 53 Takte messen die Lücke nach RETI, keine
allgemeine Grenze für einen Hardwareüberlauf.

## Zusätzliche Rechnung mit freien Lüfterzweigen in B42240

Für diesen einzelnen B-Termin lässt sich die Bedingung
Bauteillüfter aus durch genauere Angaben zur Phase und zum
Sensor ersetzen. Der [Graph](reloc_x_prices.py) lässt dazu
sämtliche Lüfterzweige einschließlich Anlaufimpuls zu.

* Heizphase vor B42240 ist 2 × 42239 modulo 256 gleich 254.
  Eine Übereinstimmung mit dem PWM-Wert 254 unterdrückt die
  fallende Flanke. Die beiden CBI bei 0x2b7e6 und 0x2b7f8
  entfallen daher bei jedem Duty-Wert.
* Der Zähler für den Temperaturdienst hat nach dem Fortschalten
  den Stand 12 modulo 391. Weder der Zweig bei 196 noch der
  bei 391 wird ausgeführt. Die privaten Zähler müssen intakt sein.
* ADC-Rohwert 3908 innerhalb des offenen Messbereichs. Der
  Statuszweig bei 0x2b8ec entfällt. Alle drei Einträge der
  Kanaltabelle 13, 15 und 12 wählen MUX5, daher entfällt
  0x2b99a. Alle sechs Ausschlüsse werden zusätzlich an jedem
  aufgezeichneten Befehlsweg geprüft.

So kostet B42240 höchstens **534** Takte mit freien Lüfterzweigen
und 498 bei zusätzlich abgeschaltetem Lüfter. Setzt man für
diesen B-Termin 534 statt 517 ein, ergibt sich für die
47.846 Gruppen höchstens 348 + 164 + 534 + 145 + 85 = **1276**.
Bei der gröberen 553 würden sich hier 1295 ergeben.

Das ist eine Empfindlichkeitsrechnung für die Kosten des einen
Interrupts. Die beobachteten U-Werte, die Fallauswahl von A und
die Flagtermine bleiben Voraussetzungen. Ein echter Druck mit
laufendem Lüfter kann schon im Vorlauf andere Entscheidungen
erzeugen. Die vier Takte Differenz lassen sich nicht auf einen
solchen Druck übertragen.

## Wiederholung

Wie [bei N138](reloc_x_ack.md) mit den C-Modulen zuerst im
PYTHONPATH und dem gebundenen avr-objdump im PATH. BOOT ist
der bisherige Boot-Checkout, FW der saubere Stand 64cd6eef.
Die zwei frischen Verzeichnisse A und N bleiben außerhalb von
Git. Der Auswerter mit CPython und NetworkX verlangt 16
abgewiesene Datenänderungen und drei abgewiesene Änderungen
an Lüfterzustand und Befehlswegen.

```sh
pypy3 -B parallel/a/reloc_x_adc.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 3006.zip "$A"
pypy3 -B parallel/a/reloc_x_adc.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 1442.zip "$N"
python3 -B parallel/a/reloc_x_adc_check.py "$FW" "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip "$A" "$N" "$PILOT_RAW/steady" "$T5/steady.t5"
```

| Datei je Bild | SHA-256 |
|---|---|
| prefix.json | `1b46fd7dfc2b9e261caa9c7fac1dbb203315e386506616832eba2589676b42b3` |
| samples.jsonl | `df20408eff005c8efbe678c9130d07205d4f3b9650d9dfd5f9a51a8b3a59df9f` |
| tail.jsonl | `ed5769bd3590f55f9cef6a744c5b17cec543fb34d83b9d7c0338a5f8a3264aa4` |
