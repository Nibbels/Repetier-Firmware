# RF2000-X44 · Was nach N169 noch ankommt

## Die abgebrochene Fahrt

Bei [N169 auf Arduino #2995](solo_endpoint_flow.md) wird am vierten Byte ein DOR-Status gesetzt. Die [Hostprüfung](solo_restart_credit.py) verfolgt denselben Sender bis zur Rückkehr bei Takt 17.354.799. Die letzte vollständige Bestätigung für N164 erreicht ihn bei 17.280.000. Er hat 155 Pakete gesendet und 150 quittiert bekommen. Keine Bestätigung ist unterwegs oder angebrochen. N165 bis N169 belegen 110 von 127 Bytes. Für das nächste Paket N170 fehlen fünf Bytes Guthaben.

Die Firmware hat bereits alle 3.410 Bytes des V2-Stroms aus dem UART gelesen, das letzte bei 17.294.526. Bei Rückkehr liegen noch 91 Bytes im Empfangsring der Firmware. Bei diesem Schnitt kann derselbe Sender ohne weiteres Guthaben kein zusätzliches Paket liefern.

## Erste Initialisierung mit erhaltenem RAM

Die [Zusatzprüfung](solo_restart_tail.py) verwendet denselben 8.192-Byte-Abzug und die synthetische X44-Auto-Bank der [stummen Startkontrolle](solo_trip_restart.py). Der Bootloader läuft bei stiller Gegenstelle bis zum Zeitablauf. Die folgenden Takte zählen ab Anwendungseintritt. Als Zusatzlast steht dort bereits ein Zeichen mit RXC, FE und DOR im modellierten UART. Die Anwendung schaltet den Empfänger bei 36.238 ab und verwirft den Altstatus. Erst bei 8.752.796 nimmt sie wieder Zeichen an. Geprüft werden ganze Bytes bei 250.000 Baud mit 640 Takten Abstand.

**Weitersendender Testhost.** Ab Freigabe sendet er fünf neue V2-Pakete und beginnt jeweils frühestens 640 Takte nach dem vollständig gesendeten nummerierten `ok` ein weiteres. Er ignoriert absichtlich Fehlermeldungen und `// action:cancel`. Bei diesem Belastungstest mit 256 G1 und abschließendem M104 S160 kommen alle 5.646 Bytes an. Der Ring läuft 22-mal um, maximal 110 Plätze sind belegt. Das größte Lesealter beträgt 595 Takte. Zwischen `RequestStop:` und `// action:cancel` liegen 57 Fehlerantworten mit `ok 47` bis `ok 103`, zusammen 1.885 Bytes. Der Host muss die beiden Zeilen einzeln erkennen. Das Abbruchsignal ist bei 13.569.749 vollständig gesendet, während noch weitere Pakete folgen. Jedem der 257 nummerierten `ok` geht unmittelbar `Error: THERMAL EMERGENCY` voraus. Kein Befehl gelangt in die Ausführung.

**Alte Pakete.** Die Zusatzläufe spielen N165 bis N169 erneut ein. Sie simulieren getrennt angelieferte Kopien außerhalb des obigen Kreditverlaufs.

| Zweig | Erstes Byte vollständig | Beobachtung |
|---|---:|---|
| `cuts` | 10.335.000 | Alle 111 Restlängen von 110 bis 0 Bytes. 6.105 Lesungen, maximal 376 Takte. Ring jeweils leer, aber in 105 Fällen bleibt ein angebrochener Eingaberahmen. In 58 Fällen erscheint mindestens ein nummeriertes `ok`. |
| `phases` | 10.306.387 bis 10.307.026 | 640 Taktlagen mit je 110 Bytes über den Heizabbruch hinweg. Alle 70.400 Bytes gelesen, maximal 529 Takte. Pro Lauf sind bei Messende erst 44 Bytes aus dem Ring entnommen. |
| `edge` | 8.753.437 | Restlängen 41, 40 und 39 bei Timer1-Zählerständen 254, 255 und 253. Alle Daten liegen schon vor dem Heizabbruch im Ring. |

Im Zweig `edge` trifft bei 40 Bytes das Löschen von TCCR1A den oberen Umkehrpunkt des PWM-Zählers. Bei dieser Umschaltung setzt das bisherige Modell einen Zählerstand von 1 bis 254 voraus. Nur für diese eine Umschaltung prüft `UpperTurn` den Grenzfall getrennt. Bei Takt 10.334.086 sind 160.905 Teilertakte vergangen. Der Rest bei Division durch 510 ist 255. Der letzte Teilertakt liegt sechs CPU-Takte zurück. Bis zum Wechsel in den CTC-Modus sieben CPU-Takte später folgt kein weiterer Teilertakt. Andere Umschaltzeitpunkte am oberen Umkehrpunkt bleiben offen.

Die kurzen Läufe enden an der ersten Schleifengrenze frühestens 800.000 (`cuts`, `edge`) bzw. 52.000 Takte (`phases`) nach Eintritt in die Hauptschleife. Das Empfangsregister zu lesen, den Ring zu leeren und den Parser abzuschließen sind verschiedene Ereignisse.

In den vier längeren `reports`-Läufen und bei `follow` beträgt das Fenster 19.500.000 Takte. Die unveränderten 26 Diagnosebytes ergeben trotz des anfänglichen Altstatus wieder das bisherige RAM-Abbild. Beim vollständigen alten Fenster folgen zuerst `Resend:1` und `skip 166` bis `skip 169`. Insgesamt gibt es im Beobachtungsfenster sechs Wiederholungsanforderungen. Fehlen die ersten 15 Bytes, erscheint `ok 0` nach einer thermischen Fehlermeldung. Vier frische G1 und M104 S160 werden jeweils mit Fehler und Zeilennummer beantwortet.

Alle geprüften Neustarts erkennen den unterbrochenen Heizvorgang vor dem Eintritt in die Hauptschleife. Erst danach wird der Empfangsring ausgelesen. Kein Eintrag in die Befehlswarteschlange, kein Aufruf der Befehlsausführung, keine Schritt- oder Heizimpulse und kein EEPROM-Schreibvorgang. Ein `ok` belegt hier keine Ausführung. Ein alter Druckauftrag darf nach einem Neustart nicht fortgesetzt werden.

**Grenze.** H2 bleibt für den tatsächlichen Resetübergang, Empfang im Bootloader, über den Baudwechsel reichende Zeichen, beliebige Brückenpuffer und weitere Fehler- und Zeitfolgen offen. Die Aussagen gelten für den ersten Neustart mit gesetzter Heizmarkierung. Für einen weiteren Neustart nach ihrem Löschen bleibt die frische Sitzung aus der bisherigen Prüfung Voraussetzung. Kein Hardwarelauf und keine Freigabe.

## Wiederholung

Die [vorbereiteten Eingaben](solo_endpoint_flow.md#wiederholung) einschließlich des #2995-Archivs weiterverwenden. Eigenes neues Ausgabeziel für den RAM-Abzug wählen. Unter Linux mit CPython 3.12 und PyPy 3.11, Assertions aktiv, jeweils außerhalb der Quellbäume.

```sh
set -eu
python3 -B "$R/solo_restart_credit.py" "$FW" "$OBS" "$NEW" "$SHA" "$out/app" "$out/restart.bin"
for mode in cuts phases edge reports follow
do
    pypy3 -B "$R/solo_restart_tail.py" "$mode" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$out/restart.bin" >"$out/restart-$mode.log"
done
```
