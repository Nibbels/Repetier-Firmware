# X44 · Die letzten vier Kombinationen bei der ersten Übernahme von N17

**Im geprüften Ablauf ist der Sender schon vor den beiden späten
Timer1-Stellen aus.** Das gilt auch bei beiden Heizanforderungen,
einer zulässigen Timer3-Synchronisierung und bis zu 231 Takten für
den frühen E-Dienst. Dazu braucht die Rechnung die fortlaufende
Schieberegel der UART, die 18 einzelnen Veröffentlichungen der
Statuszeile und den unten begrenzten Ausführungsweg.

Bei der [längeren Heizfreigabe](wait_slowgrant.md) blieben bis
zur ersten Empfangslücke genau vier Paarungen übrig. Es sind
`0xe8f6` und `0xe802` im alten Timer1, jeweils mit dem IN bei
`0xe436` oder der CLI bei `0xe438` im Vordergrund. Der
[Prüfer](wait_readyline.py) verfolgt den Sender **bis vor** beide
Timer1-Stellen. Die letzte angerechnete Auswahl ist `0xe8f4`.
Ein dort beendeter Leer-TX löscht UDRIE0. Der unterbrochene
Vordergrund kann es im laufenden Timer1 nicht erneut setzen.

## Welche Ausführungen erfasst sind

* Die [direkte erste Übernahme](wait_fresh.md) verwendet den neuen
  Platz mit 30 X-Schritten, die Werte der ersten Modellschicht,
  keine ältere Restzeit und eine Z-Differenz von −320 bis +320
  bei der dortigen Z-Uhr. Die 1.923 Aktivierungen je Programm
  ergeben 15 verschiedene Folgen von Öffnungen bis zur letzten
  angerechneten Stelle. Die sechs Kontrollen bei ±321 gehören
  nicht dazu.
* Beim Einreihen ist der normale Sendering leer, UDRIE0 aus und
  UDR frei. Ein älteres Zeichen darf im Schieberegister laufen.
  Nach dem Einreihen veröffentlicht der Vordergrund die 18 Bytes
  von `busy: processing` mit CR und LF. Jede Rückkehr bei
  `0x2a0cc` schließt die Freigabe für genau ein weiteres Byte ab.
  Ein noch nicht abgeholtes Byte hat dann einen aktivierten Sender.
  Kein Marker, fremder Schreiber, zusätzlicher Text oder Abbruch.
* Der [G1-Ablauf](wait_joined.md) wird an sechs Stellen mit den
  Timer1-Folgen verbunden. Das sind jeweils IN und CLI vor dem
  Hotend ohne oder mit zweiter Anforderung sowie vor dem Bett.
  Die Auswahl des unterbrechenden Timer1 selbst zählt nicht für TX.
  Zwischen dem Einreihen und dieser Unterbrechung läuft kein anderer
  Timer1. Die Timer1-Fortsetzung erreicht die angegebenen Stellen
  mit ihren beobachteten eigenen Takten und Öffnungen.
* Für den Vordergrund streicht die Rechnung jeweils die ganze
  Entscheidung ab `0x2a0ba` bis vor den RET, den Sensorabschnitt
  ab `0x1f414` bis vor `0x1f4a6` und eine frühere Heizsperre ab
  `0xe438` bis vor `0xe414`. Die dortige Zeit und alle enthaltenen
  Öffnungen entfallen. Längere Wege dürfen an denselben Fortsetzungen
  eintreffen. Der übrige Ablauf muss die behaltenen Zeitabstände,
  Öffnungen und Veröffentlichungen in derselben Reihenfolge liefern.
  Andere Rückwege oder zusätzliche Arbeit außerhalb des Budgets
  erfordern eine neue Prüfung.
* Es gelten die [Dienstbudgets einschließlich der Aktivierung](wait_slowgrant.md).
  Für 15.270 + 512 eigene Vordergrundtakte ergibt sich der
  Fixpunkt 42.469. Somit können A, B, Überlauf und RX insgesamt
  höchstens 10 + 17 + 10 + 2 + 66 = **105 Auswahlen** übernehmen.
  Der Vergleichstermin lässt auch den dort geforderten Nachlauf zu.
  Spätere Abschnitte werden mit dieser Zahl vorsichtshalber mitbezahlt.

## Rechnung über die 18 Bytes

Die Uhr zählt nur die behaltenen eigenen Takte im Vordergrund und
im ersten Timer1. Die Ausführungszeit eingeschobener Dienste fehlt
auf dieser Uhr. Für jedes Byte i werden zwei obere Grenzen je
zulässiger Zahl konkurrierender Dienste berechnet.

1. Pᵢ ist der Zeitpunkt der Rückkehr aus der Veröffentlichung.
   Die i-te Auswahl mit Byte liegt spätestens an der ersten freien
   Öffnung streng nach Pᵢ, der vorigen Auswahl und der Fälligkeit
   für UDR. Gleichzeitige Ereignisse werden damit ungünstig gezählt.
   Hat die UART das Byte bereits, ist dieselbe Grenze eingehalten.
2. Sei Tᵢ die reale Auswahlzeit, Sᵢ die Zeit auf der gekürzten Uhr,
   Uᵢ die reale UDR-Fälligkeit. Die nächste reale Fälligkeit ist
   höchstens max(Tᵢ + 42, Uᵢ + 640). UDR wird 42 Takte nach
   TX-Auswahl geschrieben. Nach diesem TX sind mindestens
   Tᵢ − Sᵢ + 74 Takte ausgelassen. Die ausgelassene Zeit nimmt zu.
   Für die um die bisher ausgelassene Zeit verminderte Fälligkeit
   folgt deshalb **Rᵢ₊₁ ≤ max(Sᵢ − 32, Rᵢ + 566)**, mit R₁ = 0.
   Das gilt auch beim Leerlaufen des Schieberegisters. Zusätzliche
   ausgelassene Zeit kann die nächste Grenze nur vorziehen.
3. Bei Budget b kann der gesamte Vorrat vor diesem Schritt verbraucht
   sein. Alternativ steht mindestens eine weitere Auswahl für einen
   anderen Dienst zur Verfügung. Der späteste Index ist das Maximum
   aus dem ersten Fall und dem Index für b − 1 plus eins. So werden
   alle Aufteilungen des Gesamtbudgets erfasst. Jeder verdrängende
   Dienst zählt einmal. Der 19. Schritt ist die Auswahl bei leerem
   Ring. Ein früherer Leer-TX kann kein noch wartendes Byte überholen.

Die [Tests](wait_readyline_test.py) vergleichen die Indexrechnung mit
einer vollständigen Verteilung der Dienste auf kleinen Zeitrastern
unter einer realen zweiten Uhr. Grenzgleichheiten, verlängerte
Abstände und ausgeschöpfte Öffnungen sind eigene Fälle.

## Ergebnis über alle 15 Timer1-Folgen

Die Abstände gelten für 105 fremde Dienste und beziehen sich auf die
gekürzte Uhr bis zur letzten zulässigen Auswahl. Die letzte Spalte ist
eine getrennte Sensitivitätsprüfung bis insgesamt 210 Diensten.

| Unterbrechung | Kleinster Abstand in Takten | Alle Folgen abgedeckt bis |
|---|---:|---:|
| Hotend allein, IN oder CLI | 63 | 140 |
| Hotend bei zwei Anforderungen, IN | 572 | mindestens 210 |
| Hotend bei zwei Anforderungen, CLI | 573 | mindestens 210 |
| Bett, IN | 6.668 | mindestens 210 |
| Bett, CLI | 6.669 | mindestens 210 |

Ersetzt man die fortlaufende Schieberegel durch höchstens 640
Takte **ab jeder UDR-Schreibung**, bleiben nach RETI 608. Diese
lockerere Rechnung reicht an beiden Bettstellen in allen 15 Folgen.
Am Hotend reicht sie hier in keiner Folge. Das ist eine Grenze
der Rechnung. Kein Byteverlust ist daraus ableitbar.

Unter den gemeinsamen Bedingungen sind damit alle 46 Paarungen der
ersten Aktivierung bei TX bis 84 bzw. alle 45 bei TX bis 74 bis zur
ersten Lücke abgedeckt. Die 214 bzw. 273 Paare der allgemeinen
Ausgangstabelle werden nicht pauschal vermindert. Die Gültigkeit
des Zustands ab Druckstart, andere Belegungen, spätere Timer1 und
die gesamte Empfangsfolge bleiben getrennte Fragen.

## Ein gemeinsamer Aufruf

Der Prüfer wiederholt zuerst den [Satz aus 16 Berichten](wait_bundle.md).
Er benötigt die vollständige geprüfte Fortschrittsdatei und ein
Verzeichnis außerhalb des Repositorys. Mit `--fresh` werden auch
bereits vorliegende Teilberichte neu berechnet. Die letzte Rechnung
läuft immer neu. Ab `research/task0032-ports` mit aktiven Assertions
und den [gebundenen Eingaben](../solo_auto.md#wiederholen) ausführen.

```sh
python3 -B joint/wait_readyline.py "$W/source" "$W/observer" "$W/progress.json" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" --cache "$W/bundle"
python3 -B -m unittest joint.wait_readyline_test joint.wait_bundle_test
```

Alle vier Programme stimmen an 9.136 abgerufenen Adressen und in den
Ergebnissen überein. SHA-256 der sortierten JSON-Zeile mit LF
`524804b31614d2d6f3368dc4e0f52d559519e6a7127cb47f72231240bfe01814`.

`conditional=True`, `prepared=True`, `firstGapOnly=True`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
