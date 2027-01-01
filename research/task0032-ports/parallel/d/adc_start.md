# Vom Timer3-Start zur ersten ADC-Veröffentlichung

**Die Einmalbedingung für TOV3 lässt sich aus einem kurzen Stück
des normalen Startwegs bis in den laufenden Betrieb fortsetzen.**
Auf RF2000-X44 im Diagnosepaar #3002 und #1438 liegen zwischen der
anfänglichen Löschung von TOV3 und dem Ende der ersten 64 fristgerechten
COMPB höchstens 286.504 CPU-Takte. Eine zusätzliche Zeitmessung vom
Start der Heizüberwachung bis zum ersten wirksamen B ist unter den
folgenden Bedingungen entbehrlich.

Der [Prüfer](adc_start.py) benutzt die [Bildbindung](wrap_current.py),
die Zeitrechnung aus [b_once](b_once.md) und die verknüpfte
Initialisierungsfolge. Die Programmstellen beziehen sich auf
1f6acee1. Die Aussage beginnt im normalen Initialisierungsweg.
Sie belegt keinen vollständigen Boot und keine Druckvorgeschichte.

## Voraussetzungen am Eingang

Der Start führt über die geprüften Befehle in main in der gezeigten
Reihenfolge. Keine unerwarteten Zugriffe, Maskenänderungen, ungültigen
Speicher- oder Stackzugriffe, Rücksetzungen oder Ausfälle. Timer0 läuft
normal /64 mit OCR0B = 64. B und Timer1 sind bis zu ihrer Einrichtung
gesperrt. Interrupts entsprechen [dem geprüften Satz](wrap_current.md).
Der ungestörte Einzelwandler wird wie im
[Startmodell](../../joint_start.py) initialisiert. Nach dem Aufwärmen
bleiben die [ADC- und Timer3-Bedingungen](b_once.md) gewahrt.
Ein unbekannter Einstieg in eine schon laufende Firmware benötigt
weiterhin eine geprüfte Vorgeschichte.

1. Bei 0x35986 schreibt das Programm OCR0B, bei 0x3598c sperrt
   es Timer1. Die spätere Freigabe bei 0x36112 liegt hinter der
   B-Freigabe. Der Prüfer zählt die direkten Schreibstellen zu
   TIMSK0, TIMSK1 und ADCSRA in den geprüften Programmen.
2. Der Probenzähler wird bei 0x35e68 auf null gesetzt. 0x35ebe
   startet die erste Wandlung mit 0xd7. Die Schleife über 0x35ec2
   wartet auf das Ende. Das Ergebnis wird bei 0x35eca und 0x35ece
   gelesen und verworfen. 0x35f00 startet nach der Kanalwahl die
   warme Messung durch Schreiben mit gesetzten Bits 6 und 4. Beim
   ersten wirksamen B läuft diese Messung bereits oder ist fertig.
3. Die kritische Folge sperrt ab 0x36086, löscht TIMSK3, stoppt
   und initialisiert Timer3. Zeitnull ist das Ende des OUT an
   0x360ba. Von dort bis einschließlich des Löschens von OCF0B
   bei 0x360e0 vergehen 19 eigene Takte. Nach SREG-Wiederherstellung
   bei 0x360c8 bis einschließlich der CLI bei 0x360de liegen neun
   Befehle. Auch wenn vor jedem eine Auswahl erfolgt, reichen
   19 + 9 × 262 = **2.377**. Die zulässigen Dienste verschachteln
   sich hier nicht und nach RETI läuft mindestens ein Befehl.
4. Ab dem B-Löschen bleibt I bis über das Setzen von OCIE0B bei
   0x360e8 gesperrt. Bis zum ersten wirksamen Flag werden volle
   256 × 64 Takte angesetzt. **Vor dem ersten Dienst läuft der
   Vergleich noch nicht im 4.096er-Raster.** Bei Gleichstand
   mit dem Löschen reichen sowohl ein bleibendes Flag als auch
   der nächste reguläre Treffer. Damit liegt das erste Flag
   spätestens bei 18.761 ab Zeitnull.

## Fortsetzung ohne Zirkelschluss

Mit 64 × 4.096 + 4.032 + 1.567 als konservativer Zusatz ergeben
sich 286.504 < 16.777.216. Der Zusatz verwendet den unverfeinerten
B-Rumpf. Für den ersten möglichen Fristfehler müssen nur frühere,
bereits fristgerechte B die Einmalbedingung erfüllen. Der Zieldienst
selbst wird bis zum Schreiben von OCR0B mit 112 Takten berechnet.
Bei einem noch laufenden Vorgänger ist dessen eigene Frist bereits
erfüllt. Dadurch kann der erste Fristfehler mit den
[15er-](floor15.md) bzw. [16er-Grenzen](timer_floor.md)
ausgeschlossen werden.

Nach 64 fristgerechten B enthält jedes solche zurückliegende Fenster
mindestens eine ADC-Veröffentlichung. Das folgt wie in [b_once](b_once.md)
aus 7.391 < 8.192 für erfolgreiche Übernahmen und der 32er-Schwelle.
Diese Veröffentlichung prüft TOV3 und quittiert es bei Bedarf.
Seitdem reicht die Zeit bis zum Ende eines weiteren fristgerechten
B für höchstens einen neuen Timer3-Überlauf. Dabei müssen die
Zeitzuordnung und das Löschen von TOV3 gültig bleiben. Ein ungelöster
Gleichstand beim Löschen von TOV3 ist kein Gegenstand dieser Aussage.

## Auswirkung auf ADC und Heizüberwachung

[Die Stempel- und Ausgangsrechnung](wrap.md#abgelaufene-freigabe)
gilt unter ihren zusätzlichen Bedingungen. Als Grenze bis zur
B-Auswahl gelten 3.834, denn die Rechnung für 3.946 enthält an jedem
Ende einen festen Zuschlag 112. Bis zur Kontrolle von Timer3 genügen
ab Auswahl die [auf dem neuen Bild geprüften 95 Takte](wrap_current.md).
Für den Heizrahmen genügt auch die volle B-Laufzeit. Der Prüfer
setzt die separat nachgerechneten B- und Überlaufgrenzen ein.

| CPU-Takte höchstens | Ab 15 mit Einmalbedingung | Ab 18 ohne Einmalbedingung |
|---|---:|---:|
| Sichtbares B bis RETI | 4.826 | 4.966 |
| Zwei Veröffentlichungen desselben Kanals | 791.258 | 791.398 |
| Alter des jüngsten abgeschlossenen Stempels beim Lesen | 1.053.402 | 1.053.542 |
| Verbleibend bis Altersprüfung, mindestens | 546.598 | 546.458 |
| Timer3-Vergleich bis beide Ausgänge low | 8.281 | 8.281 |
| Timer5-Vergleich bis beide Ausgänge low | 529.370 | 529.510 |

Die Tabelle setzt drei Kanäle, 32 erfolgreiche Übernahmen je Charge,
einen Stempel zu Chargenbeginn, korrekte Überlaufzuordnung und
6.250 Timer3-Ticks als inklusive Altersgrenze voraus. Sie gilt für
die eingeschwungene Folge. Bei Timer3 muss der Vergleich sichtbar
und freigegeben bleiben, bei Timer5 die Fortschrittsfreigabe gesperrt
und die Überwachung aktiv bei gerader Heizphase. Die Zahlen betreffen
die Software. Die Entnahme durch den Vordergrund, die Reservierung,
ein vollständiger P0-Nachweis und das physische Abschalten bleiben
eigenständige Prüfungen von A.

## Wiederholung

Wie [b_once](b_once.md#wiederholung). Die [Tests](adc_start_test.py)
zählen alle 16.384 ersten Timerphasen, den maximalen Stempelversatz
und die offenen Gleichheiten an den beiden Fristen. SHA-256 der
sortierten JSON-Zeile mit LF
`ffd22dbbb366e5298cbe10786d497b3e8857c2aabc04f60ea6838e15429ac5d9`.

```sh
python3 -B -m parallel.d.adc_start "$SOURCE" 3002.zip 1438.zip
python3 -B -m unittest parallel.d.adc_start_test
```
