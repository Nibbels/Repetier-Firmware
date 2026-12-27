# 0032 H1 · E-Schuld bei wechselnder Richtung im RF2000-X44

```sh
python3 -B "$R/solo_signed_service.py" "$CURRENT" "$ZIP" > signed-service.json
```

Der [Prüfer](solo_signed_service.py) verwendet Quelle und Archiv aus [#2994](solo_handoff.md). Er übernimmt die IRQ-Rechnung für dieses Programm und die Prüfung beliebig langer Folgen von Buchungsfenstern aus [joint_eservice.py](joint_eservice.py). Die folgenden Grenzen gelten bedingt ab ausgeglichener Bilanz. Zeitangaben sind CPU-Takte.

## Bewegung bis zur Entleerung

Pro kurzer X-Linie sind 30 oder 31 Flanken und 0 bis 4 E-Basisbuchungen in beliebiger Richtung zugelassen. Auch Anfahrten mit 1.402 X und 4 E bei mindestens 1.072 Takten sowie reine Fahrten ohne E dürfen beliebig dazwischenliegen. Jede produktive Linie beginnt mit der Bresenham-Phase null. Eine Buchung mit ihrem eventuellen ECMP-Zusatz liegt als abgeschlossene Transaktion zwischen vorheriger und zugehöriger X-Flanke. Innerhalb der Linie wird der Mindestabstand der X-Flanken aus der Tabelle vorausgesetzt. Über den Linienwechsel werden null Takte angesetzt. Lücken im Nachschub dürfen beliebig lang sein.

| Mindestabstand kurz | Max. Vorhalt L | Max. ECMP je Buchung in 2⁻²³ | Basisbilanz q | Betrag offen p | Netto für sicheren Puls | Ab drain() bis letzter Puls |
|---:|---:|---:|---:|---:|---:|---:|
| 2.103 | 17 | 0 | −21 bis +4 | ≤ 21 | 26 | 151.850 |
| 2.103 | 17 | 8.388.608 | −22 bis +5 | ≤ 22 | 28 | 158.516 |
| 1.072 | 34 | 0 | −38 bis +4 | ≤ 38 | 43 | 265.172 |
| 1.072 | 34 | 413.767 | −39 bis +5 | ≤ 39 | 45 | 271.838 |

**Lesebeispiel mit laufendem Nachschub.** In Zeile zwei erzwingen netto 28 neu gebuchte Schritte einschließlich ECMP in einer Richtung bereits mindestens einen physischen Schritt in dieser Richtung im selben Fenster. Das gilt auch mit zwischenzeitlichen Umkehrungen. Der Unterschied zwischen gebuchter und ausgegebener Summe ist die Änderung von q, also höchstens 27. Schon 24 Nettobuchungen ohne den gewünschten Puls erzwingen ihn innerhalb von weiteren 19.585 Takten, wenn ab dann keine Gegenbuchung erfolgt. Bei ausschließlich kurzen Linien mit drei oder vier gleichgerichteten Basisbuchungen sind höchstens 276 X-Flanken ohne diesen Puls möglich. Das gilt nach beliebiger Vorgeschichte aus dieser Familie und für beide Richtungen. Die letzte Zahl setzt höchstens elf Flanken je Buchungsabstand voraus. Hinzu kommen eine möglicherweise schon gebuchte erste Flanke und höchstens 2 + ⌊19.585 / 2.103⌋ Flanken mit maximal einem Linienwechsel während der Dienstfrist.

## Rechnung

Es gelten durchgehender Besitz des E-Ausgangs, Advance mit I = 36, höchstens 40 Ticks alter Restwartezeit, Timer0 mit Vorteiler 64 und die [IRQ-Voraussetzungen](solo_handoff.md) aus dem Ergebnisfeld `timing.premises`. Kein Abbruch, keine Sperre, Neuinitialisierung, Kalibrierung, Rücksetzung des ECMP-Rests oder vorzeitige Entleerung. Vorhalt liegt jederzeit zwischen null und L. Im letzten Abschnitt ab Eintritt in `drain()` entfallen neue Buchungen und Vorhaltänderungen durch andere Aufrufer.

- Bis zur Auswahl sind einschließlich EEPROM 3.963 Takte angesetzt. Mit Aufruf und Freigabe eines übernommenen Vergleichsziels ergeben sich R = 4.234. Bei gleichbleibendem Bedarf von mindestens zwei Schritten in einer Richtung sind es bis zum ersten Puls F = 1.378 + 2 × 64 + R + 2 × (42 × 64 + R) + 1 = 19.585. Darin liegen die Timer1-Sperre, ein übernommenes Ziel, alte Wartezeit und einmal DIR. Danach genügen B = 38 × 64 + R = 6.666 je Puls. Ab Eintritt in `drain()` ersetzen 323 Takte die 1.378 und auch die letzte Umkehr ist zugelassen.
- Für jedes Fenster ganzer Transaktionen mit Dauer t und vorzeichenbehafteter Summe A gilt 10 B |A| ≤ C + 9t. Die Fensterprüfung berücksichtigt Innenabschnitt, Suffix und Präfix. Ganze Zwischenlinien können die Differenz nur verringern. E-freie Zeilen können entfallen. Bei voller ECMP-Spanne kosten Basis und Zusatz zusammen höchstens zwei Schritte. Für die letzte Zeile gilt zusätzlich die exakte Identität 2²³ × Summe der signierten Zusatzschritte = Summe der signierten Verhältniswerte + Anfangsrest − Endrest. Pro Fenster reicht ein einziger Restzuschlag von höchstens 2²³ − 1 Einheiten, auch bei wechselndem Verhältnis und beliebig vielen Umkehrungen. Die vier C sind 66.660, 154.740, 75.432 und 153.491. Schon bei 413.768 Einheiten scheitert die letzte Rechnung an der wiederholten Linie mit 30 X und 4 E. Das ist eine Grenze dieses Verfahrens.
- q = p − Vorhalt bleibt bei Vorhaltänderung konstant. Ein Puls bewegt q um eins zum negativen Vorhalt. Für die positive Richtung setze x = q, für die negative x = −q − L. Nur Buchungen bringen x von höchstens eins auf mindestens zwei. Solange x ≥ 2 bleibt, sind mindestens zwei Schritte dieser Richtung offen. Von der auslösenden Buchung an gilt 10 B (x − 1) ≤ C + 9t − 10 max(0, t − F). Der Höchstwert rechts liegt bei F. Mit U = 1 + ⌊(C + 9F) / (10B)⌋ folgt −L − U ≤ q ≤ U. Für p gilt |p| ≤ L + U. Diese Grenzen lassen auch bei der nächsten Buchung Platz für beide Schritte.
- Für eine ununterbrochene Folge mit p ≥ 2 oder p ≤ −2 erhöht sich die rechte Seite der gleichen Rechnung für |p| um höchstens 10 B L aus der Differenz des Vorhalts. Die Folge dauert höchstens C + 10 F + 10 B (L − 1) Takte, in Zeile zwei also 1.417.150. Nach der letzten Freigabe des Vorhalts ohne neue Buchungen ist bei |q| ≥ 2 die Richtung bis auf den letzten Schritt bestimmt. Dieser ist dann bereits ausgerichtet. Spätestens nach F + (L + U − 1) B Takten ist die Bilanz in diesem Fall ausgeglichen.

## Tatsächlich ausgeführte Gegenproben und Grenze

Auf dem verlinkten AVR-Programm laufen die maskierte Queue-Buchung von `0x32644` bis `0x3256a`, die Vorhaltänderung, der vollständige COMPA-Vektor, die Entleerung und ausgewählte M400-Aufrufe. Die Prüfung beginnt am bereits zugelassenen E-Slot. Eingesetzte Zustände umfassen auch künstliche Randwerte. Die Takte zwischen Aufrufen werden in diesen Funktionsproben nicht simuliert.

16 Folgen prüfen beide Richtungen mit vier alten Vergleichsabständen, Aufhebung eines gehaltenen Schrittes durch Nachschub, erzwungene Umkehr und die nächste Umkehr mit oder ohne noch laufende Wartezeit bis M400. In einer Folge mit 256 Buchungen wechseln Vorhalt und ECMP zwischen den Diensten. Das Programm führt 113 DIR-Schreibzugriffe aus und endet mit ausgeglichener Bilanz. 13.272 Einzelbuchungen prüfen die ECMP-Überträge an den Rundungsgrenzen, darunter 6.636 mit Zusatzschritt. 1.620 Entleerungen mit 28.620 gezählten Pulsen prüfen die Freigabe des Vorhalts und den letzten Schritt. 32 davon beginnen mit gesperrtem Vergleich und einem nach Freigabe des Vorhalts noch auszurichtenden Einzelschritt.

**Offen bleibt die Zeit bis zur Entleerungsanforderung.** Bei einem einzelnen Gegenschritt können E-freie Fahrt und Leerlauf ohne Endtermin fortdauern. Auch eine neue Buchung kann die Schuld aufheben. Die Netto- und Zeitgrenzen belegen keine individuelle Pulsfrist für diesen Fall. Eine durchgängige Zeit ab Hostsendung oder während beliebiger Queue-Arbeit bis zum Eintritt in `drain()` und die Einhaltung der Linienannahmen für beliebigen G-Code sind separat zu prüfen.
