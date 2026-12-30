# X44 · Erste binäre Zeile N15

**Auch bei offener Z-Korrektur erreicht RX das erste Byte innerhalb
von 1.243 Takten und das zweite innerhalb von 1.255.** Für den
gebundenen Start mit ausgeglichener Korrektur und ruhenden Tasten
sind **alle 22 Bytes von N15** abgedeckt. Bei den Positionen 10 bis
12 sind die 1.279 Takte bis zum Lesen von UDR0 ausgeschöpft. Ein
sofort erneut fälliger Timer1 ist in beiden Rechnungen erlaubt.

Der [Prüfer](wait_rxv2.py) verwendet die vier Vorgeschichten von
Arduino #2995 nur bis zur Hostfreigabe C bei Takt 120.474.342.
Byteenden folgen aus dem [Sender](wait_activeascii_host.md) von
C + 10.640 bis C + 24.080 in Schritten von 640. Die Rechnung verwendet
keine späteren beobachteten Dienste oder Lesungen.

## Voraussetzungen ab C

Es gelten die [Übergabe](wait_rxhandoff.md), die dortigen normalen
Leerlaufpfade und die [Empfangsbedingungen](wait_rxbusy.md). Ab dem
ersten V2-Byteende ist TX aus. Bis zur letzten Lesung von N15 bleibt
es dabei, insbesondere ohne `wait` oder Fremdausgabe. Gültige Eingabe,
gesunder Parser und ungestörter Betrieb bleiben vorausgesetzt. Vor
der letzten Entnahme kann der [V2-Leser](wait_activeparse.md) N15
weder bestätigen noch zur Ausführung freigeben. Bewegungsqueue und
aktiver Zeiger bleiben leer, E-Salden null und COMPA aus. Ein schon
eingegangenes Byte von N16 kann N15 im UART nicht überholen.

* Bei C sind 26.887 COMPB und 7.350 Überläufe abgeschlossen.
  [68 Temperaturticks](wait_rxtick.md) stehen 68 getrennte
  Erneuerungen gegenüber. Der Zähler steht bei 299. Mit der
  [Obergrenze](wait_activequota.md) von acht weiteren COMPB bis
  C + 25.359 sind es höchstens 307 von 391. Am Schleifenkopf läuft
  keine Temperaturverwaltung. Daher gilt der
  [Vordergrund ohne positive Heizfreigabe](wait_rxgrant.md) mit
  F(1) bis F(7) von 300, 301, 316, 317, 321, 323 und 325.
* [ADC und Timer0](wait_rxpoll.md) sind an B26880 mit Veröffentlichung
  und die folgenden sieben Proben gebunden. Dazwischen bleiben vom
  vorherigen RETI zum nächsten Flag mindestens 3.591 Takte. Timer3
  läuft erst bei 127.771.904 wieder über. Die nächsten COMPB-Flags
  beginnen bei +730 alle 4.096 Takte, die Überläufe bei +666 und
  +17.050. Es gibt keine ADC-Veröffentlichung, keinen Heizungsrahmen
  und keinen Ausgleich des 125er-Zählers im Fenster. Zur
  engeren Rechnung gelten zusätzlich die Bedingungen für `quiet`,
  einschließlich X24 aus, aller elf Tasten HIGH und letzter Aktion null.

## Leere Queue mit oder ohne Z-Auftrag

Die [breiten Timer1-Pfade](wait_rxwarm.md) erlauben einen Rest von
`stepperWait`, beliebige DIR- und Endschalterwerte. In der engeren
Rechnung sind bei C sowohl das Korrekturziel als auch der ausgeführte
Anteil null. Die [Auftragsgeometrie](wait_job.py) liefert bei
X = 1.432, Y = 0 und nominalem Z = 256 unter dem unveränderten
Referenzprofil mit den Nullversätzen wieder Ziel null. Das setzt den
seit G28 unveränderten Sense-Offset null voraus. Eine neue Erhöhung
erfordert `queuedMotionMoving()` und damit einen aktiven Eintrag.
Eine Neuberechnung im Leerlauf ändert das Ziel also nicht. Die
[Schreiberprüfung](wait_activehome.md) schließt eine erste Änderung
des Istwerts aus null im Interrupt aus.

Bei Gleichheit nehmen die Tests an `0x310f0`, `0xec84` und `0x30f8e`
den kurzen Weg. Die Graphen mit Aufrufkontext umfassen dann 599
Leerlauf- und 562 Restzustände. Die Prüfung lässt beide Kombinationen
von altem und frischem Timer1 zu. Pro frischem Aufruf gibt es auf
jedem Weg mindestens zehn garantierte Öffnungen.

## Erste mögliche Verspätung

1. Vor dem ersten Byte konkurrieren mit Timer1 und TX nur Überlauf
   und COMPB. Bereits ein laufender Dienst wird voll belastet. Für
   B26888 bis B26890 reichen bei offener Korrektur und den breiteren
   Tastenpreisen die Rückkehrgrenzen +2.305, +6.395 und +10.677.
   Der erste Überlauf endet bis +2.316. B26890 muss vor +10.640
   ausgewählt sein, darf aber noch 37 Takte laufen. Beim ersten
   Byte genügen damit 37 + 671 + 300 + 202 + 33 = 1.243 Takte.
   Mit einem vorigen RX nach seiner Entnahme bleiben höchstens
   49 statt 37 Takte. Das nächste B-Flag kommt erst bei +13.018.
2. Für die engere Rechnung endet B26890 bis +10.319. Nach dem
   Empfangsbeginn sichert jeweils ein früheres Byte die nächste
   Fortschreibung. Das erste Byteende strikt nach dem vorigen
   B-Flag erzwingt dessen Abschluss in höchstens 1.919 Takten. Damit
   reichen die Zeit bis zur OCR-Rückschreibung und die Restzeit
   für die warme Wandlung. Es wird nur ein Byte vor dem jeweils
   untersuchten verwendet.
3. Der Prüfer beginnt eine [Wartefolge](wait_rxbusy.md), wenn das
   vorige Byte strikt vor dem nächsten Ende gelesen war. Bei
   Gleichstand läuft die Folge weiter. Für jede Startposition
   werden die Timer0-Dienste ab dem vorigen Byteende und jeder
   frühere RX der Folge gezählt. Frühere Flags hatten Vorrang vor
   der vorigen RX-Auswahl. Verdrängte Öffnungen werden auf den alten
   Timer1, den Vordergrund und einen frischen Timer1 verteilt.

| Lesung in ununterbrochener Folge | Bis UDR0 ab erstem Byteende | Prüfgrenze |
|---|---:|---:|
| Erste | 1.279 | 1.279 |
| Zweite | 1.616 | 1.919 |
| Dritte | 1.699 | 1.919 |

Im knappsten Fall genügen 49 für den RX-Rest, 313 für den alten
Timer1 bis RETI, 316 im Vordergrund, 202 für den frischen Timer1,
286 für COMPB, 80 für den Überlauf und 33 bis UDR0. Die dritte Lesung
liegt vor dem vierten Byteende. Ohne die engeren Tastenpreise lässt
die Rechnung selbst bei ausgeglichener Korrektur sieben erste
Lesungen offen. Ein Verlust ist damit nicht beobachtet.

**Offen bleibt die V2-Vorgeschichte ab N16**, einschließlich eines
möglichen Rückstands aus der letzten Lesung von N15, ACK15 und der
ersten Queue-Veröffentlichung. Keine Hardwarefreigabe.

```sh
python3 -B -m unittest joint.wait_rxv2_test
python3 -B joint/wait_rxv2.py "$W/source" "$W/2995.zip" "$W/Csrc" "$W/observe4" "$W/joined8" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`f9575aa0b052e93876b14d3b729c98f8a565f5eadd4092102e741ff63324572f`.
