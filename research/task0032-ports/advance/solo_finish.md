# X44 Solo · E-Versorgung und M400 in sechs V1-Modellfahrten

**Alle 5.052 E-Buchungen bleiben spätestens nach 26.198 CPU-Takten
(1,638 ms bei 16 MHz) dauerhaft gedeckt.** Über vier absichtlich
leergefahrene Bewegungsqueues, einen Prüfsummenfehler und den
ungestörten Vergleich reicht die Differenz aus gebuchten Schritten
und ausgegebenen Nettoflanken von −9 bis +1. Alle sechs Fahrten
enden bei 840 Grundschritten plus zwei Schritten aus ECMP.
Untersucht sind die [vier beheizten Fahrten](../joint/solo_focus_pair.md)
und die beiden [ausgefallenen Übertragungsfenster](../joint/solo_window.md)
auf Arduino #3000 mit je 209 G1 und 16 Schichten.

## Wann die Grundmenge gedeckt ist

Die [Auswertung](solo_finish.py) stellt jeder positiven Buchung ihre
bis dahin aufgelaufene Grundmenge b gegenüber. M zählt die
vorzeichenbehafteten Nettoflanken. Entscheidend ist das Minimum von M
ab dem jeweiligen Zeitpunkt bis zum Ende. Die erste Stelle nach oder
bei der Buchung, ab der dieses Minimum b erreicht, gilt als Deckung.
Damit kann eine spätere Rücknahme des Vorhalts keine frühere
Unterdeckung verdecken.

* 4.952 Buchungen sind schon bei der Veröffentlichung gedeckt.
* Bei den übrigen 100 fehlt genau ein Schritt. Das sind die jeweils
  ersten Buchungen der 96 Schichten und der vier zusätzlichen
  Wiederanläufe. Sie sind alle vor der nächsten Buchung gedeckt.

Bei allen 100 Anläufen steht der Vorhalt zunächst auf null. Für den
gehaltenen Schritt ist die Richtung unbekannt oder rückwärts. Nach
der zweiten XY-Flanke steigt der Vorhalt auf eins. Bei `0x3131a`
sind dann zwei Vorwärtsschritte ausführbar. Von der Buchung bis
dorthin vergehen bis zu 21.826 Takte. **Ab dieser Aktivierung**
folgt der erste E-Schritt spätestens nach 5.352 Takten, innerhalb
der [Dienstfrist](interval.md) von 19.585. Die beiden Höchstwerte
treten an verschiedenen Stellen auf. Die erste E-Flanke kommt noch
vor der dritten XY-Flanke. Beide gezählten Flanken betreffen dieselbe
Achse, zusammen rund 0,013 mm Sollweg bei 152,38 Schritten/mm.

## E-Dienst

| Fahrt | COMPA | Bis Auswahl | Bis Rückkehr | Bis Deckung ab Buchung |
|---|---:|---:|---:|---:|
| steady | 2.348 | 457 | 655 | 26.150 |
| pause | 2.365 | 466 | 697 | 26.198 |
| aligned | 2.363 | 466 | 611 | 26.198 |
| fault | 2.349 | 477 | 667 | 26.150 |
| ack | 2.356 | 444 | 613 | 26.117 |
| gap | 2.365 | 505 | 736 | 26.095 |

Auswahl und Rückkehr zählen ab dem Vergleichsflag. Die Maxima der
Spalten können zu verschiedenen Aufrufen gehören. Alle 14.146
Dienste bleiben innerhalb der [Dienstgrenzen](interval.md) von
3.963 Takten bis Auswahl und 262 eigenen Takten.

Die Prüfung läuft in beiden Richtungen. Bei jeder beobachteten
Übergabe gilt offener Auftrag minus Vorhalt gleich gebuchte Menge
minus Nettoflanken. Bei ausführbarem Auftrag ist COMPA eingeschaltet.
Bei eingeschaltetem COMPA stimmt der zur Übergabe vorgemerkte Termin
mit der Fälligkeit des folgenden Dienstes überein. Umgekehrt hat
jeder Dienst eine solche Übergabe. Das E-Intervall bleibt bei 36.
Ein inaktiver Timer bei einzelnem Gegenschritt ist erlaubt.

## M400

Zeitnull ist jeweils die letzte steigende Y-Flanke. N229 M400
läuft bereits mit belegter Queue. Bei +602 Takten wird der letzte
Platz entnommen. Dann stehen 843 Nettoflanken, kein Vorhalt und
ein ausführbarer Rückschritt im Saldo. Wie bei der
[Richtungsprüfung](solo_settle.md) kommt die letzte E-Flanke
ohne Eingriff der Entleerung zustande.

| Fahrt | Letzte E-Flanke | Ende des E-Nachlaufs | Eintritt in `drain()` | Wartefunktion erfolgreich zurück | M114 |
|---|---:|---:|---:|---:|---:|
| steady | 954 | 3.622 | 4.973 | 5.172 | 15.905 |
| pause | 953 | 3.596 | 4.628 | 4.827 | 15.640 |
| aligned | 957 | 3.571 | 5.152 | 5.351 | 16.780 |
| fault | 953 | 3.595 | 3.932 | 4.753 | 15.597 |
| ack | 954 | 3.555 | 5.415 | 5.614 | 17.043 |
| gap | 954 | 3.599 | 1.801 | 2.000 | 12.889 |

Die erste Prüfung bei leerer Queue sieht Z ausgeglichen und den
E-Saldo bereits bei null. Bis zum Eintritt in `drain()` vergehen
ab der CLI 89 Takte. Bis zur erfolgreichen Rückkehr aus
`waitForMotion` bei `0xb352` folgen 199 weitere Takte. In `fault`
kommen 622 Takte durch einen Timer1-Aufruf hinzu. In `gap` ist
COMPA bei der Rückkehr noch eingeschaltet. Der letzte Dienst
kehrt bei +3.599 zurück, ohne eine weitere Flanke auszugeben.

Die Wartefunktion kehrt somit binnen 0,351 ms zurück. M400 kann
anschließend noch die Z-Korrektur neu berechnen. Als obere Grenze
für den Abschluss des gesamten Befehls dient der Aufruf von N230
M114 spätestens nach 1,066 ms.

## Geltungsbereich und Nachprüfung

Die [zusätzliche Beobachtung](solo_finish_run.py) setzt beim
gemeinsamen Vorlauf unmittelbar vor N15 an. Sie liest erstmals bei
wieder gesetztem I-Bit nach Schreibzugriffen auf den E-Zustand,
OCR0A oder TIMSK0. Für die Schlussprüfung werden zusätzlich die
erreichten Befehlsadressen im M400-Zweig aufgezeichnet. Die sechs
ursprünglichen Rohspuren müssen bytegenau erhalten bleiben.

Für den Nachlauf gelten die [Eingaben für #3000](../joint/solo_focus_pair.md#wiederholen).
`advance.solo_finish_run` erwartet unter Linux mit PyPy 3.11 und
aktiven Assertions in dieser Reihenfolge Quellstand 35798809,
Archiv #2992, Bootloader, avr-objdump, Archive #2995 und #3000,
Verzeichnis der vier Referenzspuren, Verzeichnis der beiden
Fensterspuren und ein neues Ausgabeverzeichnis. Dieses Verzeichnis
ist das einzige Argument von `advance.solo_finish` unter CPython
mit aktiven Assertions. SHA-256 der sechs Ausgabezeilen mit LF
ist `6d409d3bccf67d3cbbfd5374d7b9db753ebd20cab69938a10609db22b5fb7e87`.

Die Aussagen gelten für diese sechs vollständigen Modellverläufe.
Andere Konturen, Flusseinstellungen, Sendefolgen, reale
Treiberbewegungen oder die mechanische Wirkung bleiben offen.
Insbesondere gilt keine Frist für das Eintreffen von M400.
