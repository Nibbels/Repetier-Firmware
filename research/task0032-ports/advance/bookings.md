# H1 · X44 mit wechselndem Fluss bis zur Entleerung

**Höchstens elf E-Schritte der bereits gebuchten Grundmenge einschließlich
ECMP können noch fehlen.** Das gilt für die drei [F5880-Profile](../joint/step_capacity_profiles.md)
auf Arduino #2995 bei festem E-Intervall I von 36 bis 40 Timer0-Ticks.
M221 darf je G1 zwischen 33 und 300 % wechseln und DigitFlow die Menge auf
bis zu 30 % reduzieren. Beim gemischten Profil mit wechselndem Fluss war
bisher für I = 36 die Obergrenze 26 belegt. Für die weniger dichten
Geometrien gelten die [engeren Fristen](interval.md) weiterhin.

| I | Bis auf eine Flanke ab Buchung | Vollständig bei passender DIR oder mindestens zwei fehlenden Flanken | Ab drain bis zur letzten Flanke, gemischt |
|---:|---:|---:|---:|
| 36 | 79.579 | 86.245 | 751.790 |
| 37 | 80.155 | 86.885 | 758.830 |
| 38 | 80.731 | 87.525 | 765.870 |
| 39 | 81.307 | 88.165 | 772.910 |
| 40 | 81.883 | 88.805 | 779.950 |

Alle Zeiten in CPU-Takten. Die letzte Spalte verlangt zusätzlich die
unten hergeleitete Grenze des Vorhalts und keine neuen Aufträge.
Ein einzelner Gegenschritt ohne Folgebedarf oder Entleerung hat
weiterhin keine allgemeine Frist.

## Voraussetzung an die Übergabe

Es gelten die [Betriebsbedingungen](../joint/step_capacity_profiles.md)
für Advance mit 20 ms, 152,38 Schritten/mm für X und 280 für E,
ausschließlich vorwärts gebuchter Grundmenge und ECMP bis 419.431 / 2²³.
Die [Dienstbedingungen](interval.md) gelten für das jeweilige feste I.
Der E-Schrittrest aus `ExtrusionPlanner` und der separate
ECMP-Rest laufen über die Linien hinweg weiter. Die ausgeführten Profile
dürfen einander in beliebiger Reihenfolge folgen, sofern ihre X-Zahlen
und E-Anforderungen erhalten bleiben. Das gilt auch bei Pausen im
Nachschub unter fortbestehendem Dienst. Ein erneutes Senden absoluter
Koordinaten oder beliebige Zwischenbefehle gewährleisten das nicht.

Auf dem [Quellstand 1b16d032](https://github.com/Nibbels/Repetier-Firmware/tree/1b16d0320fe91624862b47eaf07987b5c74c0f00/Repetier)
übernimmt `Motion.cpp` das vorbereitete Ergebnis vor `storeRepeat()`.
Die Speicherteilung vergleicht auch die Achsdifferenzen und den
Vorhaltfaktor. `finishQueuedSegment` initialisiert für den zweiten
Durchlauf die Schrittfehler erneut. Eine so geteilte Queue-Zelle zählt
als zwei quantisierte G1. Erforderlich sind vollständige, in Reihenfolge
ausgeführte Linien ohne Verwerfung oder zusätzliche Änderungen am Rest.

## Warum der Rundungsrest nur einmal kostet

Nach der [gekürzten Arbeitsrechnung](../joint/step_capacity_clip.md)
vergehen zwischen zwei Pulsen bei durchgehend mindestens zwei fehlenden
Schritten höchstens (I + 2) × 64 + 4 − 48 + 216 ≤ **2.860** angerechnete
Timer1-Takte. Die 48 Takte nach der Zählerprobe gehören zum unveränderten
COMPA-Rückweg bei kleinem, positivem I. Die physische Frist bleibt länger.
Auf einer Linie mit N X-Schritten und e > 0 E-Grundbuchungen stehen
W = 1.045 N + 46 e − 54 zur Verfügung. Auch für e = 0 sind es mindestens
672 N. Der [Prüfer](bookings.py) verfolgt dazu alle drei Kontexte der
X-Flanke bei `0x2d65e` im Timer1-Graphen ohne Annahme eines E-Schritts.
Jeder führt über die Öffnung bei `0xe7a4`. Der Mindestpreis schließt
das Ende desselben Aufrufs und die Kappung an den Öffnungen ein.

Seien w die positive binary32-Anforderung pro Linie und r und r′ die
Schrittreste vor und nach ihrer Quantisierung. Es gilt

    e ≤ w + 2⁻²⁴ + r − r′.

Die Subtraktion der nächsten ganzen Schrittzahl ist exakt. Bei
Schrittzahl null bleibt w erhalten, sonst liegen die Operanden
innerhalb eines Faktors zwei. Beim Addieren des Rests bleibt der
exakte Betrag höchstens eins. Für die Rundung genügt daher 2⁻²⁴.
Auch die abschließende Korrektur um eins ist im betreffenden
Halbintervall exakt. Beide Reste liegen in [−0,5, 0,5).

Bei ρ = 419.431 / 2²³ und K = 2.958 gilt 2.860 (1 + ρ) − 46 < K.
Für den Überschuss d = 2.860 (1 + ρ) e − W und eine Obergrenze a für
w + 2⁻²⁴ genügt deshalb

    d ≤ K (r − r′) + max(K a − 1.045 N + 54, K − 672 N).

Der zweite Term im Maximum deckt e = 0 auch bei wachsendem Rest.
Die geprüften a sind 2,626 für 7/8 X, 10,501 für 30/31/1.402 X,
525,001 für 1.524 X und 2.688,001 für 12.191 X. Nur bei sieben X
ist der Beitrag des Maximums positiv, mit 506,708. Der größte
zusammenhängende Beitrag bleibt selbst bei Wiederholung 506,708.
Jedes neue Profil beginnt mit einem Beitrag unter −507. Über jedes
Fenster ganzer Linien kostet die Restdifferenz zusammen weniger als K.
Somit gilt D ≤ 3.465. Die beiden Teilstücke am Rand behalten den
Abzug von 2.190 aus der Arbeitsrechnung. Ganze X-Linien ohne
E-Buchung dazwischen werden mitgezählt.

## Von der Bilanz zur letzten Flanke

Für die gebuchte Grundmenge b, Nettoflanken M und Vorhalt in [0,L]
gilt ab ausgeglichenem Start

    −L ≤ q = b − M ≤ 1 + ⌈1 + ρ + (19.585 + 2.190 + 3.465) / 2.860⌉ = 11.

Damit passen jederzeit zwei weitere Buchungen in die Aufnahmereserve.
Aus [erstem Puls und Folgedienst](interval.md) folgen für die bleibende
Grundmenge 19.585 + 9 B und unter der DIR-Bedingung 19.585 + 10 B
mit B = (I + 2) × 64 + 4.234.

Bei M220 bis 100 % und der [Energiegrenze](../solo_e_inputs.md)
von 14.939 Schritten/s sind die oberen Q16-Faktoren kurz, gemischt
und auf 80 mm gleich 458, 491 und 289. Der alternative Nenner
liegt bei höchstens einem angeforderten Schritt über N − 1.
Die Vorhalte sind damit auf 104, 111 und 65 begrenzt. Das
Aufrunden bei Absenkung kann den vorherigen Vorhalt nicht erhöhen.
Bei gemischten Profilen gilt das Maximum der beteiligten Grenzen.
Beim Entleeren fällt der Vorhalt weg, q bleibt. Bis zur letzten
Flanke genügen 18.530 + (max(L, 11) − 1) B Takte ab Eintritt in
`drain()`. Die Wartezeit bis zum Aufruf und die mechanische Wirkung
sind offen.

## Nachprüfung

Mit aktiven Assertions, NetworkX 3.4.2 und den [Eingaben für #2995](../joint/step_capacity_clip.md)
benötigt `advance/bookings.py` zuerst den sauberen Quellstand und
dann das Arduino-ZIP. Der Lauf prüft 137.484 Hostzeilen, den
Timer1-Graphen, 144 Kalibrierungsfälle und 600 vorbereitete
AVR-Entleerungen mit 14.880 Pulsen. Die Funktionsprobe simuliert
keine Zeit zwischen Aufrufen. Die [vier Gegenprüfungen](bookings_test.py)
laufen als Modul `advance.bookings_test` zusammen mit den neun Tests
aus `joint.step_capacity_profiles_test` und `joint.step_capacity_clip_test`.
Der Nachweis gilt für die angegebenen Voraussetzungen und das geprüfte
Bild. Keine allgemeine Druck- oder Gerätefreigabe.
