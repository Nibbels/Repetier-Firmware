# Solo X44 · Spätere Byteenden bis M114

**Die RX-Auswahl lässt sich über alle Empfangspausen der vier [Druckfahrten](solo_build_print.md) hinweg erhalten.** Dazu muss jedes Byte zwischen seinem bisherigen Ende und der bisherigen Auswahl des zugehörigen RX liegen. Zwischen zwei Enden müssen mindestens 640 Takte liegen. In jeder Fahrt gibt es für einzelne Bytes bis zu 453 Takte Spielraum. Bei jedem der 256 G1 hat dagegen schon das erste Byte unter diesen Regeln keinen Spielraum. Die Aussage lässt sich daher nicht auf beliebige Verzögerungen ganzer Pakete ausdehnen.

| Pause vor N238 | G1 mit Spielraum im Paket | Verschiebbare Byteenden im Binärteil | Dezimalstellen der Anzahl möglicher Zeitfolgen | Queue bei Prüfung N238 und N239 |
|---:|---:|---:|---:|---|
| 0 ms | 158 | 399 | 339 | je 39, beide verbunden |
| 200 ms | 153 | 399 | 326 | je 14, beide verbunden |
| 275 ms | 144 | 365 | 302 | je 2, beide geschützt |
| 500 ms | 149 | 377 | 316 | je 4, Wiederanlauf und dann verbunden |

## Welche Verschiebungen erfasst sind

Die ersten 68 ASCII-Bytes bleiben unverändert. Für die folgenden 5.666 Binärbytes sei a die Folge der bisherigen Byteenden und s die Folge der bisherigen RX-Auswahlen. Für jedes neue Ende t gilt a ≤ t ≤ s. Der [Sender](solo_build_delay.py) berechnet die späteste gemeinsame Lösung von hinten. Er wählt für das letzte Byte s und davor jeweils das Minimum aus s und dem nächsten gewählten Ende minus 640. Die zeitlichen Grenzen hängen also voneinander ab. Kein Byte wird vorgezogen. Der Freigabezeitpunkt nach jeder fünften offenen Sendung bleibt erhalten.

Im [verwendeten Modell](joint_start.py) wird ein fälliges Byte vor der Vektorauswahl in den Empfangspuffer gelegt. Ein späteres Byte kann keine frühere Auswahl hinzufügen. Vor der bisherigen Auswahl hätte der ursprüngliche RX bei freiem Zugang und ausreichender Priorität bereits gewonnen. Bis zu dieser Auswahl ist das Byte wieder vorhanden. Frühere Bytes werden in derselben Reihenfolge gelesen. Der FIFO ist dabei höchstens so voll wie zuvor. Der Schluss gilt mit gleicher Vorgeschichte ab der ersten Binärsendung, unveränderten Daten, ohne Übertragungsfehler und ohne Abfrage des Empfangszustands außerhalb von RX. Damit bleiben auch die Bestätigungen für die späteren Pakete erhalten. Die Wartezeit bis zur UDR-Lesung kann nur sinken.

Der [Zähler](solo_build_window.py) bildet für jedes zulässige Byteende die Summe der Möglichkeiten des Vorgängers, der mindestens 640 Takte früher abgeschlossen sein muss. Vorwärts, rückwärts mit gespiegelten Intervallen und nach Beschränkung auf die späteste Lösung ergibt sich jeweils die gleiche ganze Zahl. 1.600 kleine Kombinationen sind gegen vollständiges Aufzählen geprüft. Drei weitere Kontrollen verwerfen zu frühe, zu späte und überlappende Byteenden. Die großen Zahlen geben die Anzahl diskreter Lösungen dieser Ungleichungen an. Eine Wahrscheinlichkeit oder Anzahl real ausgeführter Drucke folgt daraus nicht.

## Ausführung der beiden Randfälle

Für beide Bauwege und alle vier Pausen wurden die ursprüngliche und die späteste Folge vom Bootloader bis M114 simuliert. Sämtliche 13 Dateien der späteren Varianten stimmen zwischen Arduino und Native bytegenau überein. Gegenüber der ursprünglichen Variante blieben alle Auswahl- und Rückkehrzeitpunkte, UDR-Lesezeitpunkte, Bestätigungen und Flanken gleich. Die höchste beobachtete Lesezeit liegt erneut bei 948 Takten. Die aufgezeichneten Paketgrenzen beschreiben weiterhin den nominellen Sender. Die Liste `wire` enthält die tatsächlich verschobenen Byteenden.

Eine Beobachtung ändert sich außer den Ankunftszeiten. Bei 200 ms verschiebt sich das Byte mit Index 5.719 von 149.370.673 auf 149.370.675. Bei der SREG-Wiederherstellung in Takt 149.370.674 sieht die [Diagnose](solo_route.py) jetzt keinen wartenden RX. Der geschützte Befehl für das untere Stackzeigerbyte bleibt erhalten. Der RX beginnt weiterhin bei 149.370.675. Der Prüfer fordert genau diesen einen entfallenden Eintrag.

Bei 275 ms belegen beide Abfragen bei 0x170ee zwei geschützte Plätze. Die erste Prüfung findet in beiden Fällen zu spät statt. Es fehlen dieselben [6.430 und 6.489 Takte außerhalb der Interrupts](solo_dual_cost.md) wie zuvor. Der zweite Test wird bei beiden Übergängen übersprungen.

## Wiederholung

Zuerst die beiden Ausgangsverzeichnisse aus der [gepaarten Ausführung](solo_build_print.md) erzeugen. Danach jeweils den Namen des neuen Verzeichnisses und das ursprüngliche Verzeichnis in dieser Reihenfolge verwenden.

```sh
for program in arduino native
do
    python3 -B "$R/solo_build_delay.py" "$program" "$BUILD" "$REF" "$ZIP2992" "$BOOT" "$OBJDUMP" 2997.zip 1433.zip "late-$program" "$program"
done
python3 -B "$R/solo_build_window.py" arduino late-arduino native late-native
```

Frühere Ankünfte, andere Paketfreigaben, geänderte Auswahlzeiten und beschädigte Übertragungen bleiben getrennt zu prüfen. `releaseProof=False`.
