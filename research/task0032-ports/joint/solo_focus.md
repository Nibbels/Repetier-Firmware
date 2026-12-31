# X44 · Nachforderung im Druck und Wiederanlauf nach Sendepause

**Bei der Nachforderung von N91 lief die Kontur durch.** Eine echte
Lücke im Nachschub vor N58 ließ sie an der ersten Seite der vierten
Schicht anhalten. Nach M400 stimmen bei allen vier Fahrten die 64
Ecken samt BedMesh und die E-Bilanz. Die 840 Grundschritte und zwei
ECMP-Schritte ergeben netto 842 ohne Rest. Endmeldung X 33,17 mm,
Y 1,27 mm, Z 2,00 mm und E 3,00 mm. Beide Heizfreigaben sind aus.

Grundlage ist die [gepufferte V1-Folge](solo_heated.md) auf Arduino
#2995 mit 209 G1, vier M105 und beiden Heizkanälen. Ein Hotend,
konstante ADC-Eingänge, 16 MHz, 250 kBaud. Der [Modellsender](solo_focus.py)
nutzt die [am virtuellen Serveranschluss beobachtete Folge](solo_host_pty.md).
Er verbucht höchstens fünf offene Befehle mit 95 Byte. Jedes vollständige
nummerierte `ok` gibt einen Befehl frei. Interrupts und tatsächliche
Sendezeiten folgen aus der Simulation. Der Server auf dem Pi und die
USB-Strecke sind hier nicht beteiligt.

| Fall | RX-Byte ab N15 | Größtes Lesealter ab N15 in Takten | Temperaturzeilen | Innere Leerstände | XY-Mittel in mm/s |
|---|---:|---:|---:|---:|---:|
| steady · durchgehend | 3.980 | 719 | 4 | 0 | 16,8303 |
| fault · Fletcher-Fehler N91 | 4.139 | 820 | 4 | 0 | 16,8336 |
| pause · 2 s vor N58 | 3.980 | 617 | 3 | 1 | 14,8558 |
| aligned · 1,9786261875 s vor N58 | 3.980 | 817 | 3 | 1 | 14,9073 |

Die 89,28 mm XY-Weg beinhalten zeitlich auch die 15 Z-Wechsel.
Im ungestörten Lauf brauchen diese rund 1,14 von 5,30 s. Die Anfahrt
fehlt im Mittelwert. Die geringe Differenz zwischen steady und fault
hängt an den Zeitlagen der Dienste. Das Ausbleiben einer Temperaturzeile
trotz vier M105 ändert den Sendekredit nicht. Alle 218 Befehle ab N15
werden in jeder Fahrt genau einmal nummeriert quittiert.

## N91 mitten in der Extrusion

Das letzte Prüfbyte von N91 ist beim ersten Versuch mit 1 XOR-verknüpft.
N92 bis N95 laufen noch ein. Nach `ok 90` folgen `Error:Wrong checksum`,
eine Leerzeile, `Resend:91` und das unnummerierte `ok`. Der
[Sender](solo_retry.py) wartet danach 17 ms und liefert 64 Nullbytes
sowie die fünf gespeicherten Originale. Das unnummerierte `ok` gibt
keinen neuen Platz frei. Jeder Aufruf von N91 bis N95 folgt erst auf
das Ende seines **erneuten** Empfangs.

Vom Ende des beschädigten N91 bis zum Ende des erneuten N95 vergehen
1.921.392 Takte oder 120,087 ms. Währenddessen zählt der Prüfer 417
XY- und 36 E-Anstiege. Selbst auf die 159 zusätzlichen Bytes entfallen
14 XY- und zwei E-Anstiege. Alle 39 Antwortbytes zur Neuanforderung
werden bei 40 belegten Bewegungsplätzen veröffentlicht. Die fünf
Entnahmen während der Korrektur lassen jeweils 39 Plätze belegt.
Beide Heizkanäle werden in der Wartezeit bis zur erneuten Sendung
bedient. Der [Zeitvergleich](solo_focus_sections.py) der 79 Abschnitte
mit steady ergibt maximal 1.715 Takte oder 0,1072 ms Mehrzeit in einem
Abschnitt. Eine Queueentleerung oder ein unerklärter längerer Halt
zeigt sich dabei nicht.

## N58 erst nach dem Leerstand

Ab dem ersten möglichen Sendestart bei Takt 124.379.000 wird N58
zurückgehalten. Bei Takt 140.843.458 ist die Zeile `wait` vollständig
im Sendering veröffentlicht. Da sind noch zwölf Bewegungsplätze belegt.
Die Firmware prüft hierfür den leeren **Befehlspuffer** und mehr als
eine Sekunde Empfangsruhe. Das Hostmodell lässt den Kredit unverändert.

In beiden Läufen wird die Bewegung bei Takt 146.025.721 leer. Z steht
auf 717 von 717. Ein E-Rückschritt nach weiteren 355 Takten bringt
den Saldo auf null. Bis zum ersten Bit von N58 vergehen ab Leerstand
647,080 bzw. 625,706 ms. Die benötigte Fortsetzung folgt erst hinter
diesem M105. Ein zusätzlicher Blick in den UART hätte in diesen Fällen
keine Daten geliefert. Auf die erste Seite der vierten Schicht
entfallen 704,382 der 705,052 ms bzw. 683,874 der 684,310 ms Mehrzeit.
Kein anderer Abschnitt dauert mehr als 0,535 ms länger als in steady.

## Bleibt pro Lage etwas zurück?

Der [Vergleich](solo_focus_sections.py) zählt Vor- und Rückschritte
getrennt bis zum Ende jedes Z-Wechsels und nach der letzten Lage
bis M114. Die Strecke zwischen zwei solchen Messpunkten deckt
jeweils eine vollständige Lage ab. An den 64 Lagenenden aller vier
Fahrten ist beim Abschluss der vierten Seite noch ein E-Rückschritt
offen. Er erfolgt nach höchstens 355 Takten. Die Nettoposition
stimmt danach jedes Mal mit der bis dahin gebuchten Menge überein.

In steady und fault ergeben sich auch getrennt nach Richtung in
jeder Lage identische Zahlen. Bei beiden Pausen entstehen nur in
Lage vier vier zusätzliche Vor- und vier zusätzliche Rückschritte.
Damit stehen dort 68 vorwärts und 15 rückwärts statt 64 und 11,
jeweils netto 53. Ab Lage fünf stimmen beide Richtungen wieder
einzeln überein. Das schließt einen wachsenden Buchungsfehler
in diesen Läufen aus. Ob am Wiederanlauf eine sichtbare Naht durch
Druckänderung oder Materialaustritt entsteht, misst das Modell nicht.

## Wann die Heizregelung noch sendet

Der [UART-Abgleich](solo_focus_tx.py) rekonstruiert aus den Schreibzugriffen
auf Kopf, Ende, UCSR0B und UDR0 die Reihenfolge der Bytes. Er ordnet
jeden Datenzugriff und die Abschaltung je einem realen Modellinterrupt
zu. Aus der Doppelbelegung von Schieberegister und UDR ergeben sich
die Endzeiten der LF-Zeichen. Die Nummern und Zeiten stimmen mit
allen 872 Quittungen überein.

Bei den 498 positiven Heizfreigaben ab N15 ist der Ring leer **und**
UDRIE0 aus. Bei 28 ist auch die Bewegungsqueue leer. In 26 dieser
Fälle war `wait` bei zwölf Plätzen die letzte Ausgabe. Unter den
[Bedingungen für neun Plätze](solo_txturn.md) genügt deren Abarbeitung
schon für das Abschalten. Die zwei übrigen Freigaben folgen nach einer
neuen Ausgabe bei Leerstand. Dafür gilt diese Rechnung nicht.

In aligned beginnt N58 gezielt 31.000 Takte vor dem in pause beobachteten
Reglertermin. Der tatsächliche Aufruf verschiebt sich auf 156.092.529
mit 17 Bytes im Ring. Der letzte leere Sendeinterrupt endet bei
156.103.674. Die Heizabschnitte bei 156.105.291 und 156.114.935
beginnen danach, der erste mit 1.617 Takten Abstand. In keinem Lauf
wird ein TX-Interrupt an `0xec26` eingeschoben. Die beiden zusätzlichen
Nullvorschläge nach dem Abschalten in aligned lassen die Ausgänge aus.

Das sind vier Verläufe ab Start. Die 17 Bytes sind keine garantierte
Obergrenze. Ein anderer zeitlicher Zusammenhang zwischen neuer Ausgabe,
Empfang, E-Dienst und offener Z-Korrektur ist gesondert zu beurteilen.
Ein vorbereiteter Byteverlust bleibt von einer ab Start erreichbaren
Störung zu unterscheiden. Keine Geräteprüfung. `releaseProof=False`.

## Wiederholen

Ab `research/task0032-ports` mit aktiven Assertions und denselben
[Eingaben](solo_bed.md) wie bei der ursprünglichen Kontur. Neues
Ausgabeverzeichnis außerhalb des Repositorys. Für die Aufzeichnung
wurde PyPy verwendet. Die gemeinsame Startstrecke kann am Aufruf von
`send()` vor N15 bei 120.503.505 Takten geteilt werden.

```sh
set -eu
mkdir "$out"
python3 -B solo_endpoint_audit.py prepare "$ARDUINO" "$out/app"
for name in steady pause aligned fault
do
    python3 -B -m joint.solo_focus "$name" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$out/$name"
done
python3 -B -m joint.solo_focus_check "$out"
python3 -B -m joint.solo_focus_negative "$out"
python3 -B -m joint.solo_focus_sections "$out"
```

Der [Hauptprüfer](solo_focus_check.py) ergibt über vier Zeilen mit LF
SHA-256 `c49ecbdfbe538822326668102853a438db823ee9dc42029f8e67cdf864b1d40f`.
Alle [14 Gegenproben](solo_focus_negative.py) scheitern wie vorgesehen.
In steady stimmt die Aufzeichnung ohne die drei zusätzlichen Felder
mit der bisherigen Heizfahrt bytegenau überein.
