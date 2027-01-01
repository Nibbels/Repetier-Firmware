# X44 #3000 · Was nach einer ausgefallenen Sendefolge gedruckt wird

**Beide Modellfahrten enden nach den vorgesehenen 209 G1 mit
stimmigen 64 Ecken und 16 Schichtbilanzen.** Das X44-Programm
fordert nur dann N48 neu an, wenn diese Nummer tatsächlich fehlt.
Bei verlorenen Antworten setzt es nach N53 mit N54 fort.
Es gibt in beiden Fällen genau einen Zwischenhalt in Schicht drei.
Die ersten neuen Bits treffen erst mehr als 0,8 Sekunden nach
dem Leerlaufen der Bewegungsqueue ein.

## Was beobachtet und was vorgegeben wurde

Im [Serverversuch](solo_host_pty.md#was-nach-fehlenden-antworten-passiert)
wurden die Antworten einer virtuellen Gegenstelle vorgegeben. Hier
erzeugt das verknüpfte Arduino-Programm die Antworten, und ein
[Modellsender](solo_window.py) spielt die beobachteten Befehlsfolgen
um die Lücke nach. Die beiden Versuche laufen getrennt.

* Wie beim [Referenzlauf](solo_focus.md) startet das Programm mit
  Referenzfahrt, synthetischem Bettgitter und festen Temperaturwerten
  für Hotend und Bett. Auf N15 M114 folgen dieselben 209 G1, vier
  M105, M400, M114, M104 S0 und zusätzlich M140 S0. Fünf offene
  Nummern im Vorlauf, dann bei N47 alle Quittungen abwarten.
* **ack** überträgt N48 bis N53 am Stück (102 Byte). Alle Antworten
  hierauf einschließlich der Temperaturzeile gehen für den Sender
  verloren. Nach dem zweiten vollständigen `wait` kommen N54 bis N59
  mit zwei M105 und vier G1 (86 Byte).
* **gap** verliert die ganzen 102 Byte auf dem Weg zum Empfänger.
  Nach dem zweiten vollständigen `wait` gehen N54 bis N59 mit einem
  M105 und fünf G1 (98 Byte) an den Empfänger. Die Firmware erkennt
  an N54 die Lücke. Sie sendet genau einmal `\r\nResend:48\r\nok\r\n`.
  Den Abschluss dieser Quittung bei 155.507.434 trennen noch 33.688
  Takte vom letzten Byte der verworfenen Folge. Erst danach treffen
  64 Nullbytes und der 19-Byte-G1 N48 ein. Der nächste Befehl wartet
  auf `ok 48`. Von N54 bis N59 werden nur die neuen Kopien angenommen.
* Die Reaktionszeiten sind **Modellwerte**. Auf das zweite `wait`
  folgt nach 40 µs das erste Startbit. Die Synchronisation beginnt
  17 ms ab Ende des unnummerierten `ok`. Die PTY-Messung hatte
  andere Zeitbezugspunkte. Nach dem Wiederanlauf gilt wieder das
  Fünferfenster mit 40 µs Reaktion auf nummerierte Quittungen.
  Die M105 liegen in ack auf 53, 54, 55 und 211, in gap auf 53, 54,
  160 und 211. Die Lage späterer Abfragen und das Auffüllen ab
  `ok 48` sind Modellentscheidungen.

## Empfang und Bewegung

| Beobachtung | ack | gap |
|---|---:|---:|
| Belegte Bewegungsplätze bei Veröffentlichung des ersten / zweiten wait | 9 / 0 | 5 / 0 |
| Leerstand bis zum nächsten Startbit | 826,424 ms | 863,886 ms |
| Leerstand bis zum Ende des ersten wieder angenommenen Pakets | 826,704 ms | 886,020 ms |
| Empfangene Byte ab N15 einschließlich verworfener Daten und Synchronisation | 3.980 | 4.142 |
| Höchstes Lesealter ab Byteende, Takte | 752 | 747 |
| Größte Timer0-Überlaufzeit bis zur Quittung, Takte | 804 | 896 |
| Heizfreigaben Hotend / Bett, einschließlich Vorlauf | 70 / 70 | 71 / 71 |
| XY-Mittel der 16 Schichten mit Z-Wechseln und Zwischenhalt | 14,4640 mm/s | 14,3062 mm/s |
| Physische E-Flanken in Lage drei vorwärts / rückwärts im Modell | 67 / 13 | 69 / 15 |

Im durchlaufenden Vergleich liegen in dieser Lage 65 Vor- und 11
Rückschritte. In allen drei Fällen bleiben 54. Alle übrigen Lagen
stimmen getrennt nach Richtung überein. Am Ende sind 842 Schritte
netto ausgegeben und keine E-Schulden offen. Der Zwischenhalt kann
am Gerät trotzdem eine Naht hinterlassen.

Der [Prüfer](solo_window_check.py) rekonstruiert die 218 nummerierten
Quittungen aus der TX-Spur und prüft das Ende jeder Zeile. Er vergleicht
die beiden neuen Sechserfolgen mit den Bytes aus dem Serverprotokoll,
setzt alle Ankünfte aus den Gutschriften zusammen und gleicht sie mit
den UDR-Lesungen ab. Jede angenommene Nummer hat genau einen Aufruf
nach vollständigem Empfang. M400 liegt vor der letzten Positionsabfrage.
Beide Heizkanäle sind danach abgeschaltet. Keine dieser Messungen
garantiert das Verhalten beliebiger anderer Sendefolgen, einer realen
USB-Verbindung oder eines Druckers.

## Wiederholen

Ab `research/task0032-ports`, Linux, PyPy 3.11.13, CPython 3.12,
aktive Assertions. Eingaben einschließlich der Originalarchive
[wie im Vergleich auf #3000](solo_focus_pair.md#wiederholen).
Zwei frische Ausgaben unter `out` anlegen.

```sh
set -eu
mkdir -p "$out"
for name in ack gap
do
  pypy3 -B -m joint.solo_window "$name" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$ARDUINO" "$CANDIDATE" "$out/$name"
done
python3 -B -m unittest joint.solo_window_test
python3 -B -m joint.solo_window_check "$out" > "$out/result"
sha256sum "$out/result"
```

SHA-256 der zwei Ergebniszeilen mit LF
`9b4747bf9d154bb3f61742d25dccb49d679e5112352b7032fe00696f2f36a54b`.
Die zwei Rohspuren sind separat im Prüfer gebunden.
