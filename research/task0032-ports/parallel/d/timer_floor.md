# Gemeinsame Timer0-Grenze ab 16 Ticks

**Bei höchstens einer TOV3-Quittierung je COMPB reichen 16 Ticks
für den folgenden Zeitnachweis.** Der direkte B kann vor seiner
Auswahl höchstens drei noch nicht in den Unterbrechungskosten
enthaltene A-Dienste sehen. Der Ausschluss des vierten nutzt die
Lücken nach RETI. Er gilt für den gesamten Bereich ab 15 Ticks.
Für die beiden längeren Fenster sind die jeweiligen B-Kosten
zusätzlich entscheidend.

| Alle positiven autonomen Abstände | B mit / ohne ADC-Veröffentlichung | Bis OCR0B direkt | Mit laufendem B | Überlauf bis Quittung |
|---|---:|---:|---:|---:|
| 18 bis 254, bis zwei TOV3-Quittierungen | 1.132 / 632 | 3.946 | 3.518 | 15.102 |
| 16 bis 254, bis eine TOV3-Quittierung | 992 / 632 | 3.946 | 3.378 | 14.962 |
| 15 bis 254, zusätzliche Preisannahme | 850 / 467 | 3.946 | 3.071 | 14.160 |
| Strikte Frist in CPU-Takten | | 4.032 | 4.032 | 16.384 |

Die Zeiten bis OCR0B beginnen beim jeweiligen sichtbaren B-Flag.
RF2000-X44, [Arduino #3002 und Native #1438](current.py) auf
1f6acee1. Die [Voraussetzungen für frühe und reguläre Timer1-Wege](wrap_early.md)
und für den [verfeinerten B-Graphen](b_once.md) gelten einschließlich
gültiger Vorgeschichte, normalem Timer0, privater PWM-Speicherstellen
und der dort genannten Timer3- und ADC-Bedingungen. Auch jedes
positive Reststück liegt im angegebenen Bereich. Die erste Zeile
braucht keine Beschränkung auf eine Quittierung. Die Kosten 850 und
467 der dritten Zeile sind wie bei [der 36er-Rechnung](wrap_current.md)
**zusätzlich nachzuweisen**. Ein bloß eingeschaltetes Heizsystem
belegt sie nicht.

[A hat für ein anderes Programm](https://github.com/Nibbels/Repetier-Firmware/blob/7543151c46e834291941f5fb9332509438c41246/research/task0032-ports/parallel/a/reloc_17.md)
17 Ticks und die Möglichkeit kleinerer EEPROM-Einzelwerte untersucht.
Hier stammen die Kurven und Kosten aus den beiden Diagnosebildern.
Für As Pilot die Größen im dortigen Graphen neu einsetzen.
Keine Parameteränderung, Aussage über zulässige Gesamtprofile
oder Gerätefreigabe.

## Warum der vierte A beim direkten B nicht passt

Ein A unmittelbar nach erneuter Freigabe ist an deren Schreibstelle
mit 262 Takten eingerechnet. Alle übrigen A heißen hier frei.
Die erste Auswahl eines vor dem Schnitt begonnenen Auftrags darf
frei sein. Die [Abtast- und Rückwege](wrap18.md) liefern für den
kleinsten Abstand I in Timer0-Ticks zwei untere Schranken. Zwischen
freien Auswahlen liegen mindestens g = 101 + 64 × (I + 1) + 1.
Nach dem RETI eines freien A bleiben mindestens
d = 64 × (I + 1) + 1 − 48 bis zur nächsten freien Auswahl.
Bei neuer Freigabe liegt eine eingerechnete Auswahl dazwischen.
Ab der letzten solchen Auswahl vor der nächsten freien gilt wieder
mindestens g. Kein früher mechanischer Rückweg kann vor einem später
noch startenden A liegen. Ein terminales Abschalten beendet die Folge.

| I mindestens | g | d | 2d | 3d | 2d + g |
|---|---:|---:|---:|---:|---:|
| 15 | 1.126 | 977 | 1.954 | 2.931 | 3.080 |
| 16 | 1.190 | 1.041 | 2.082 | 3.123 | 3.272 |
| 18 | 1.318 | 1.169 | 2.338 | 3.507 | 3.656 |

Ab dem direkten B-Flag kann kein niedriger priorisierter Dienst mehr
beginnen. Ein laufender ist mit dem ersten freien A beendet. Vor B
kann ein neuer Timer1 seine ersten drei Öffnungen mit A allein nicht
überwinden. Vor dem dritten freien A in einem zurückkehrenden alten
Timer1 zählt die Teilwegkurve höchstens drei offene Befehle nach dem
ersten A, einschließlich einer möglichen eingerechneten Zusatzwahl.
Lässt man die eigenen Rümpfe der freien A auf beiden Seiten weg,
müssten zwei Lücken hineinpassen. Es gilt 2d > 1.785. Das alte
Endstück hat somit höchstens vier offene Befehle einschließlich eines
Anschnitts und der Zusatzwahl. Seine Kosten sind höchstens 1.384.

Betrachte nun ausschließlich die Zeit von der **Rückkehr des ersten**
bis unmittelbar vor die **Auswahl des vierten** freien A. Streiche
auf beiden Seiten die Ausführungszeit von A2 und A3. Übrig bleiben
drei Lücken. Ein laufender A1 am B-Flag und ein erst später beginnender
A1 werden so gemeinsam behandelt. Bis zur vierten Auswahl genügen
höchstens zehn offene Vordergrundbefehle einschließlich der beiden
möglichen Freigaben. Der letzte frische Eintritt kostet höchstens 404.

* Ohne zusätzliche A-Auswahl zwischen diesen Grenzen genügt die
  Vordergrundkurve ohne Zuschlag. Die Lücken kosten höchstens
  6 + 1.384 + 1.019 + 404 = **2.813**, während 3d ≥ 2.931 nötig sind.
* Bei mindestens einer zusätzlichen A-Auswahl reichen einschließlich
  dieser Auswahlen 6 + 1.384 + 1.223 + 404 = **3.017**.
  Die Lücke mit Zusatzwahl braucht mindestens g, die anderen
  jeweils d. Es gilt 2d + g ≥ 3.080.
* Ein durchgehend aktiver alter Timer1 braucht höchstens die
  Fragmentkurve für sieben Öffnungen und sechs Takte Anschnitt.
  Diese Grenze ist jeweils kleiner.

Somit genügen drei freie A. Mit den [sechs Kurven](wrap_early.md)
ergeben sich direkt 3.946 regulär, 3.628 bei bestehender Sperre,
3.768 beim ersten Wechsel. Eine späte Sperre nach dem letzten A
bleibt in der Endrechnung enthalten.

## Die beiden längeren Fenster

P und L bezeichnen die beiden B-Preise der jeweiligen Zeile.
Für die ersten Öffnungen eines neuen Timer1 gilt P + 2 < d. Daher
kommt A, B, A nicht in Betracht. Für jeden vollständigen Durchgang
sind mindestens zwei B verbraucht. Die Rechnung mit
[gemeinsamer Aufteilung](wrap18.md) und den frühen Rückwegen
benutzt ab dem vorigen B-Flag b = 1 und ab Umschlag b = 4.
Bis zu fünf zusammenhängende B kosten höchstens P + b × L.
Die Anschnittkosten der übrigen Dienste, die offene Befehlszahl
und die frühe Sperre sind vollständig enthalten.

Für a freie A einschließlich eines Anschnitts genügt ein ganzzahliger
Horizont H mit H + 262 < a × g. Gewählt werden a = 7 und a = 13.
Der Horizont endet spätestens an der jeweiligen ursprünglichen Frist.
Er ist selbst nur zulässig, wenn **die gesamte neue Obergrenze
strikt davor** liegt. Beim Vorgänger steht der Abzug von 4.096
erst danach an. Alle Zahlen der folgenden Tabelle zählen noch vor
dem Abzug.

| I | H für B mit Vorgänger | Bis OCR0B ab Vorgänger | H für Überlauf | Bis Quittung |
|---|---:|---:|---:|---:|
| 15 mit 850 / 467 | 7.619 | 7.167 | 14.375 | 14.160 |
| 16 mit 992 / 632 | 8.067 | 7.474 | 15.207 | 14.962 |
| 18 mit 1.132 / 632 | 8.128 | 7.614 | 16.384 | 15.102 |

Bei 16 Ticks bleiben 245 Takte bis zum Hilfshorizont und 1.422
zur Überlauffrist. Für null, einen oder zwei vollständige Durchgänge
liegen die regulären Quittungsgrenzen bei 10.665, 13.090 und 14.962.
Bei erstem Sperrwechsel ergeben sich 10.765, 13.190 und 14.755.
Keine Kurve benötigt mehr als ihre 23 nachgerechneten Öffnungen.

## Wiederholung

[Prüfer](timer_floor.py) und [Grenztests](timer_floor_test.py)
ab research/task0032-ports, aktive Assertions, NetworkX 3.4.2,
Eingaben wie bei [wrap_early](wrap_early.md#wiederholung).
Die Tests prüfen strikte Gleichheit, geänderte Preise und die
erste offene Rechnung bei 15 mit P = 992 und bei 14 mit P = 850.
Offenheit in diesem Ansatz bedeutet keine Fristverletzung.

```sh
python3 -B -m parallel.d.timer_floor "$SOURCE" 3002.zip 1438.zip
python3 -B -m unittest parallel.d.timer_floor_test
```

SHA-256 der sortierten JSON-Zeile mit LF für #3002 und #1438
`8065ce30625daf48e73cd69774e5ca6a047a2c5860e4d3f39795e1ec3dbd1080`.
