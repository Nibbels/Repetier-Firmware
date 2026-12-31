# X44 Solo #2995 mit 209 G1 und zwei aktiven Heizungen

Der [AVR-Versuch](solo_heated.py) verbindet den [Start mit
Bettfreigabe](solo_bed.md) mit der [gepufferten Befehlsfolge des
Servers](solo_host_pty.md). Die vier M105 stehen wie in Serverlauf 2
nach Bewegung 42, 92, 142 und 192. Das Modell sendet bei 250 kBaud
bis zu fünf unbestätigte Befehle innerhalb von 127 Byte. Eine neue
Sendemöglichkeit entsteht nach dem letzten Byte der nummerierten
Quittung. Die tatsächlichen Zeiten ergeben sich aus dem AVR-Lauf.

Die einzige Änderung im ASCII-Vorlauf der Kontur ist `M140 S60`
anstelle der einmaligen frühen Abfrage `M105`. Das Hotend erhält
`M104 S210`. Nach dem Anfahren von X 9,40 mm und Z 0,20 mm startet
die nummerierte Folge mit N15 M114. Die 209 Bewegungen sind die
unveränderten V1-Rahmen des gepufferten Auftrags. Auf N229 M400,
N230 M114 und N231 M104 S0 folgt zusätzlich N232 M140 S0. Eine
Wiederholungsanforderung wäre in diesem Versuch ein Abbruch.

Die Testbank, konstanten ADC-Eingänge und Modellgrenzen entsprechen
dem kurzen Heizversuch. Der [Prüfer](solo_heated_check.py) gleicht die
eingespeiste Folge mit den abgeschlossenen Lesezugriffen auf UDR0
ab. Er prüft die Quittungen, die Kontur an allen 64 Ecken und die
gemeinsame Heizfreigabe aus Timer3 und den tatsächlichen Modellpins.
Leere Bewegung, freigegebener E-Interrupt und belegter Sendering
werden jeweils beim Eintritt in den positiven Heizabschnitt bei
`0xe438` beobachtet.

## Ergebnisse

**Alle 218 nummerierten Befehle wurden genau einmal quittiert.** Die
vier M105 lieferten vier Temperaturzeilen mit `T:190.0 /210 @:250`
und `B:23.0 /60 B@:255`. Nach M400 meldet die Firmware X 33,17,
Y 1,27, Z 2,00 und E 3,00 mm. Am Ende sind beide Ausgänge LOW und
die Freigaben gelöscht.

| Messung | Beobachtung |
| --- | ---: |
| Größtes offenes Fenster | 5 Befehle, 95 Byte |
| Byte im nummerierten Auftrag bei gemeinsamer Freigabe | 3 980 von 3 980 |
| Davon bei beiden Ausgängen HIGH | 3 918 |
| Höchstes Lesealter ab Byteende | 719 Takte, rund 44,94 µs |
| Gemeinsame HIGH-Zeit mit Freigabe, einschließlich Anfahrt | 5,955 s |
| Größter Bewegungszähler | 40 |
| Zwischenentleerungen im nummerierten Auftrag | 0 |

Das höchste Lesealter trat beim ersten Byte der **Zeile N105**
auf, einer G1-Bewegung. Auch mit den 72 Byte des Vorlaufs bleibt
das höchste Alter 719 Takte. Das Modell bricht ab 1 280 Takten ab.

An allen 64 Ecken stimmen die Positionen über 16 Schichten mit der
Sollkontur und der Mesh-Korrektur überein. Nach dem Leerlaufen
ergeben die 840 regulären E-Schritte und zwei Korrekturschritte
die gemessene Nettosumme 842 ohne Rest. Die 89,28 mm XY-Kontur
benötigt 84 875 398 Takte einschließlich der 15 Schichtwechsel.
Das ergibt im Mittel 16,8303 mm/s ohne Anfahrt.

## Was belegt dieser Lauf für H2?

Die beiden Kanäle erhielten je 62 Freigaben. Beim Eintritt in
die Temperaturregelung lag einmal ein Byte im Software-Sendering.
An allen 124 positiven Heizaufrufen bei `0xe438` war der Ring
leer, davon 118 im nummerierten Auftrag. Der Bewegungszähler
war dort nie null. Bei den vier Beobachtungen mit freigegebenem
Timer0A-Interrupt für E stand er jeweils auf 40.

Ab dem ersten Heizbefehl unterbrach der TX-Interrupt Timer1
754-mal. Keine dieser Unterbrechungen lag bei `0xec26`. Die für
den [vorbereiteten
Empfangsverlust](wait_powered.md) angesetzte Kombination trat
damit trotz beider aktiver Heizungen und der Statusantworten
in dieser einen Befehlsfolge nicht auf. Andere Ankunftszeiten und
die Übertragung am physischen Gerät bleiben offen. Der frühere
Serverlauf liefert die Befehlsfolge, der Sender dieses Versuchs
ist ein quittungsgesteuertes Modell.

## Wiederholen

Ab `research/task0032-ports` mit aktiven Assertions und denselben
Eingaben wie im [kurzen Heizversuch](solo_bed.md). Das neue
Ausgabeverzeichnis liegt außerhalb des Repositorys.

```sh
set -eu
mkdir "$out"
python3 -B solo_endpoint_audit.py prepare "$ARDUINO" "$out/app"
python3 -B -m joint.solo_heated "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$out/heated.json"
python3 -B -m joint.solo_heated_check "$out/heated.json"
```
