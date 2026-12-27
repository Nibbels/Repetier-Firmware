# 0032 H1 · E-Buchungen ab G1 bis zum wartenden M400

```sh
LC_ALL=C python3 -B "$R/solo_booking.py" "$CURRENT" "$ZIP" > booking.json
```

`R` bezeichnet das Verzeichnis dieses Dokuments, `CURRENT` den unveränderten Quellstand `1b16d0320fe91624862b47eaf07987b5c74c0f00` und `ZIP` das vollständige Arduino-Archiv #2995. Der [Prüfer](solo_booking.py) benötigt Python 3.11 und GNU `readelf`. Er prüft das verlinkte Programm RF2000-X44. Es gelten getrennte Aussagen für die ausgeführten Instruktionen, die allgemeine Schuldenrechnung und die Frist bei genau begrenztem Nachschub. Alle Zeitangaben sind CPU-Takte.

## Vom absoluten Ziel zur E-Flanke

Die Ausgangslage entspricht der Bewegungsgeometrie aus [solo_chain.py](solo_chain.py). Die Firmware berechnet die abgeleiteten Einstellungen und wendet die Werkzeugeinstellungen an. Geprüft sind 152,38 Schritte/mm in X, 280 in E, Advance 20 ms und I = 36. Vorausgesetzt sind Referenzierung, betriebsbereite Treiber und Kalibriermarken bei ausgeschalteten Heizungen. Drei vorbereitete Fahrten zu je 144 X ohne E bringen X von 1.000 auf 1.432. N15 fährt **1.402 X rückwärts** bis 30. Es folgen 255 Linien mit jeweils 30 oder 31 X bis 7.802. Damit ergeben sich 9.174 X ab N15 und zusammen mit dem Vorlauf die bisherigen **9.606 X**.

Für `steady` sind die rekonstruierten 5.632 V2-Bytes N15 bis N270 identisch mit der [Referenz bei F5880](packet_check.py), einschließlich Fletcher-Prüfsummen. Der Test setzt bei den dekodierten Feldern von `Commands::executeGCode` an. Er führt je 32 Befehle vor der Bewegung aus und fügt danach M400 ein. Bei `signed` kehrt E alle acht Linien um. Für `steady` ist der ECMP-Wert fest auf 419.431 von 2²³ gesetzt, für `signed` variiert er im gleichen Bereich. Diese Eingriffe prüfen den Ausgang unter vorgegebenen Werten. UART, Parser, automatische Verhältnisbildung, reale Wartezeiten zwischen Vektoren und die Überlappung von Empfang und Bewegung sind hier nicht nachgebildet.

Der Prüfer liest die angeforderte E-Schrittzahl als binary32 am Eintritt in `MotionPlanner::prepareCheckedMove` und vergleicht sie bitgenau mit der Rechnung aus zwei aufeinanderfolgenden E-Zielen. Für jeden veröffentlichten Slot prüft er Ziel, Rest, ganzzahlige Schritte, Richtung, Q16-Gewinn und Geschwindigkeitsgrenze. Vor jeder X-Flanke prüft er den Bresenham-Rest und die interruptgeschützten Schreibzugriffe auf die E-Schuld. Die Basisbuchungen liegen bei den nullbasierten X-Indizes ⌊jn/e⌋ mit j von 0 bis e−1. Ein unabhängiger ganzzahliger Akkumulator prüft den signierten ECMP-Übertrag. Jeder aufgerufene COMPA läuft bis RETI. Der Prüfer zählt die E-Flanken samt Richtung, prüft die Bilanz und ruft COMPA jeweils bis zur Sperre auf. Der Rest des Planers und der ECMP-Rest laufen über M400 hinweg weiter.

| Folge | Basisbuchungen | davon mit Zusatz | Pulse vor / zurück | Netto | Rest in 2⁻²³ | M400 mit ausgeglichener Bilanz |
|---|---:|---:|---:|---:|---:|---:|
| steady | 896 | 44 | 1.006 / 66 | 940 | 6.711.424 | 8 |
| signed | 896 | 27 | 567 / 568 | −1 | 6.776.376 | 8 |

## 5 % ECMP, aufgerundet, bei schneller Folge

Die [Rechnung für beide Vorzeichen](solo_signed_service.md) gilt unter denselben Besitz-, Timer- und IRQ-Annahmen. Die Dienstpreise werden aus #2995 geprüft. Mit dem zusätzlichen EEPROM-Zuschlag ergeben sich weiter B = 6.666, F = 19.585 und ab Eintritt in `drain()` zunächst 18.530. Aus dem maximalen Gewinn 152 und 14.939 Schritten/s folgt der Vorhalt L ≤ 34. Die minimalen Sollperioden betragen 1.072. Für die Zeitrechnung muss dieser Abstand zwischen X-Flanken innerhalb jeder produktiven Linie eingehalten werden.

Die frühere Rechnung lässt jede kurze Linie vier Basisbuchungen kosten. Bei 30 X endet sie bereits bei 413.767 Verhältnis-Einheiten. Die neue Rechnung verwendet für **ganze Zwischenlinien** die zusätzlich geprüfte Identität

```text
e = a + r_in − r_out + ε
|a| ≤ 3,5 + 1/1024       −0,5 ≤ r < 0,5       |ε| ≤ 2⁻²⁰
```

Hier ist e die signierte Zahl ganzer Basisbuchungen, a die signierte Anforderung und r der fortgeführte Planerrest. Für eine beliebige Orientierung s = ±1 und einen Verhältnisdeckel ρ berechne den Beitrag der Linie aus s·e plus den **ungerundeten** signierten ECMP-Anteilen in dieser Orientierung. Ziehe (1+ρ)·s·(r_in−r_out) ab. Bei s·e ≥ 0 bleiben höchstens (1+ρ)·(3,5 + 1/1024 + 2⁻²⁰), bei s·e ≤ −1 höchstens ρ. Über alle ganzen Zwischenlinien hebt sich der abgezogene Term bis auf weniger als 1+ρ Schritte auf. Der ECMP-Rest kostet für das gesamte Fenster weniger als einen weiteren Schritt, auch bei wechselnder Richtung.

Für Innenstücke, Anfang und Ende zählt der Prüfer jeden möglichen Buchungsabstand bei n = 30, 31 oder 1.402 und 1 bis 4 gleichgerichteten Basisbuchungen je Linie. E-freie Abschnitte ohne Reständerung dürfen entfallen. Am Linienwechsel werden null Takte angesetzt. Das ergibt für die signierte Summe A in jedem Fenster ganzer Transaktionen der Länge t die Schranke 10 B |A| ≤ C + 9t.

| Max. Verhältnis in 2⁻²³ | C | q = offen − Vorhalt | Betrag offen | Dauer mit dauerhaft ≥ 2 oder ≤ −2 offen | Ab drain bis letzter Puls |
|---:|---:|---:|---:|---:|---:|
| 419.431 | 223.665 | −40 bis +6 | ≤ 40 | 2.619.295 | 278.504 |
| 1.668.440 | 303.524 | −42 bis +8 | ≤ 42 | 2.699.154 | 291.836 |

Bei 1.668.441 scheitert die Bedingung für ganze Linien. Das ist eine Grenze der Rechnung. Die Tabelle gilt ab ausgeglichener Bilanz für beliebige Folgen unter den genannten Annahmen mit durchgehendem Rest, ohne Abbruch oder Fremdeingriffe und ab Entleerung ohne neue Buchung. Die beiden ausgeführten Folgen prüfen einen Ausschnitt dieser Familie. Ein einzelner Gegenschritt kann bis zur Entleerungsanforderung gehalten oder vorher aufgehoben werden.

## Gegenschritt während aktiver M400-Wartefunktion

In `held` endet der Nachschub nach N16. Auf die Anfahrt mit vier positiven E-Schritten folgt eine Linie mit 31 X zum absoluten E-Ziel 0,010 mm, ohne ECMP. Der erste Slot bucht −1. COMPA bleibt gesperrt. M400 läuft bereits vor der letzten X-Flanke. Beim ersten Rücksprung aus `checkForPeriodicalActions` läuft der letzte Timer1 auf demselben Stack. Der erste Eintritt in `drain()` sieht noch −1 und schaltet die Bedienung frei. Beim nächsten Rücksprung laufen die COMPA-Vektoren bis zur Sperre. Der zweite Eintritt sieht null, M400 kehrt mit vier Vorwärts- und einem Rückwärtspuls zurück.

**Bedingte Frist ab dem ersten Timer1-Flag von N16.** Vorausgesetzt sind dieselbe feste Rampe von und bis zum Stillstand, wache Achsen, kein Z-Rest, keine Korrektur- oder Zwischenereignisse, kein Halt, keine Störung und keine weitere Planung. Für Timer1 gelten die 84 im Prüfer eingegrenzten Klassen mit je einem X-Schritt. Bis zur Entleerungsanforderung verbleiben als konkurrierende Dienste nur COMPB und Überlauf mit höchstens je einem alten Aufruf und regelmäßigem Raster ab dem nächsten Ereignis. Timer1 muss beim letzten RETI zu `0xa03c` der wartenden M400-Funktion zurückkehren. Die nächsten 31 Takte bis CLI müssen ohne weiteren fremden Dienst bleiben. Diese Phasenlage wird im Funktionstest gezielt eingesetzt.

- Einschließlich Vordergrund und Wiederaufnahme reichen 1.024 Takte. Das temporäre TOP 61.000 steht spätestens nach 1.024 + 1.567 + 10 + 390 = 2.991 Takten, vor dem kürzesten Intervall von 6.112.
- Der Fixpunkt R = 1.024 + 6.713 + (2 + ⌊R/4.096⌋) × 1.567 + (2 + ⌊R/16.384⌋) × 87 ist 15.746. Die aus der Rampe unabhängig berechneten nächsten 30 Perioden summieren sich auf 325.470. Jeweils genügen R plus Periode plus ein CTC-Takt bis zum nächsten Flag, weil Anker und Zählerprobe innerhalb von R liegen. Auch 15.746 + 47.338 bleibt unter der Aufteilungsschwelle 65.280.
- Die letzte Probe reserviert 160 Takte. Der verlinkte Pfad bis RETI kostet höchstens 115. Damit erreicht M400 CLI vor einem weiteren Timer1. Bis zum ersten Eintritt in `drain()` vergehen insgesamt höchstens 31 × 15.746 + 325.470 + 30 + 120 = **813.746** Takte. Unter den zusätzlichen Dienstannahmen der Tabelle folgen höchstens 18.530 Takte bis zum letzten E-Puls, zusammen **832.276**.

Diese Frist beginnt an der Bewegung mit bereits begrenztem Nachschub. Offen bleiben die Frist ab Hostsendung, andere Rückkehrphasen, beliebige Vordergrundarbeit und weitere Linien. Es gibt keine allgemeine Freigabe und keinen Hardwarebefund.
