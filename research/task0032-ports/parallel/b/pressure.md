# Erster ausführbarer Auftrag nur aus Vorhalt

**Zwei Linien mit null ganzzahligen E-Schritten können zwei Vorwärts-
und zwei Rückwärtspulse erzeugen.** Der [Prüfer](pressure.py) führt
den Übergang auf beiden X44-Programmen aus. Der erste Auftrag wird
noch im letzten Timer1 der ersten Linie freigegeben. Bis zur ersten
Grundbuchung zu warten würde den gesamten Vorgang übersehen.

## Wie der Zustand entsteht

Zeitnull ist hier die Übergabe an die zweite X-Linie, unmittelbar nach
der Aktualisierung des Vorhalts. Perioden in CPU-Takten bei 16 MHz.
Advance 20 ms, I = 36, Fluss 100 %, keine Drosselung, keine
ECMP-Zusatzmenge, X 152,38 und E 280 Schritte/mm. Start bei X10 Y10
Z0,5 mm und logischem E null. Motoren bereit, Restzeit null, DIR
vorwärts. Die Vorbedingung ist ein zugelassener warmer Planer.

1. Ein reiner Rückzug um 10/512 mm bei 5 mm/s bucht fünf Rückschritte.
   Nach der ersten Buchung wird ein einzelner Gegenschritt gehalten.
   Die zweite gestattet den Richtungswechsel. Nach Entleerung und
   M400 bleiben DIR rückwärts und −15/32 Schritt Rundungsrest. Die
   nächsten 70 regulären Timer1-Leerlaufaufrufe bauen die Wartezeit
   vor dem erneuten Warmup ab.
2. Zwei positive X-Linien bei F5880 erhalten nacheinander einen
   E-Zuwachs von 1/8192 und 1/320 mm, jeweils als absolutes Ziel
   in binary32. Die zweite ist 0,05 mm lang. Beide werden vor
   dem Warmup-Verbrauch geplant. Die einzelnen Anteile bleiben
   mit dem alten Rundungsrest unter der nächsten Buchungsgrenze.
   Ihre Q16-Faktoren sind 1 und 150. Die schützenden ersten zwei
   Queue-Plätze stehen dem Anschluss hier nicht entgegen.
3. Der Eingang der ersten Bewegung aus Ruhe setzt den Vorhalt auf
   null. Ihr Faktor 1 kann im zugelassenen Ratenbereich noch keinen
   Schritt auslösen. Die letzte X-Flanke dieser Linie liegt bereits
   auf LOW, wenn die nächste Linie mit ihrer tatsächlichen
   Übergaberate startet. Noch alle ihre X-Schritte stehen aus.

| Ende Linie 1 in mm | X-Schritte | Übergaberate | p = h bei Übergabe | COMPA | E-Pulse ab Übergabe |
|---|---:|---:|---:|---|---|
| 10,15 | 23 + 7 | 869 | 1 | aus | keine |
| 10,20 | 30 + 8 | 990 | 2 | an | +1, +1, −1, −1 |

Bei g = 150 gelten ab Vorhalt null die Schwellen 437 und 874
Schritte/s für einen bzw. zwei Schritte. Die erste Zeile bleibt
unter 874. Beim stehenden Abschluss verschwindet der gehaltene
Einzelauftrag durch die Rücknahme des Vorhalts. In der zweiten
Zeile wählt die erste COMPA zunächst DIR. Der Zielwert zwei bleibt
bis zur Bremsung bestehen. Schon die ersten zwei Intervalle der
acht X-Schritte mit höchstens 990 Schritten/s dauern zusammen
mindestens 32.324 Takte. Für die ersten beiden E-Pulse reichen
unter den [Dienstbedingungen](../../advance/interval.md) 19.585 +
6.666 = 26.251 Takte, solange der Bedarf bestehen bleibt. Die
ersten beiden abgeschlossenen Raten sind noch 990, denn selbst
sechs verbleibende Schritte erlauben das Bremsen aus dieser Rate.
Bei sinkender Rate kann die Hysterese den Vorhalt noch oben halten.
Nach der letzten X-Flanke setzt der stehende Abschluss den Vorhalt
auf null. Erst dann liegt im zweiten Modellfall bei leerer Queue
p = −2, h = 0, DIR vorwärts und COMPA eingeschaltet vor. Die
anschließende Entleerung endet wieder bei q = p − h = 0.
Keiner der vier Pulse ist eine Grundbuchung.

## Reichweite

Python-Modul `parallel.b.pressure`, gleiche drei Eingaben und
Ausführungsbedingungen wie [restart](restart.md). Die Prüfung
verwendet den G1-Dispatcher, die echte Queue, die 70 Idle-Vektoren,
die Berechnung beider Übergaberaten, die COMPA-Vektoren und die
Wartefunktion. Die Funktionstests bedienen scharfe Vergleiche
seriell bis zur Abschaltung. Ohne Uhrfortschreibung zwischen Aufrufen
sind dies zulässige Zustandsübergänge unter den genannten Eingaben.
Eine bestimmte Byte-, Timer- oder Heizphase folgt daraus nicht.
Die Aussage für D betrifft die mögliche neue E-Arbeit und den
Zustand bei der Übergabe. Diese Eingaben sind von den vier
V1-Wiederanläufen verschieden. Es gibt keinen bleibenden E-Versatz.
