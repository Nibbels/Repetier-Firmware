# X44 · Sechs Druckverläufe auf Arduino #3000 und Native #1436

**Alle sechs Rohspuren sind je Fahrt auf beiden Bauwegen bytegleich.**
Das umfasst die Referenzfahrt, 16 Schichten mit je vier Ecken,
die Ausgabe der E-Schritte, die beiden Heizkanäle, alle empfangenen
Bytes, Wiederholungen und den Abschluss bis nach dem Abschalten.
Der [native Prüflauf](solo_native_contours.py) verwendet die
tatsächliche ELF aus dem Build von `c48c392c`. Der Konstruktor
erreicht sein Ziel über den nativen Zwischensprung bei `0x282`.
Die [530 abweichenden Bytes](wait_activeimages.md) bleiben erhalten.

Die [vier Referenzen](solo_focus_pair.md) decken ungestörte Versorgung,
zwei Pausen vor N58 und den Prüfsummenfehler an N91 ab. Die beiden
[zusätzlichen Verläufe](solo_window.md) trennen fehlende Antworten
und fehlende Befehle ab N48. Die unabhängigen Eingaben sind fest
vorgegeben. Auf das reale Gerät, die übrigen Builds oder eine
andere Antwortfolge von Repetier-Server lassen sich die Ergebnisse
nicht pauschal übertragen.

## Zeitverhalten

Der [Abgleich](solo_native_check.py) prüft den Zeitpunkt jedes
Empfangs und die vom nativen Programm erreichten Möglichkeiten zur
Interruptauswahl. Für die ersten vier Verläufe stimmen auch die
getrennten Beobachtungsdateien der [Aufnahme auf #3000](solo_focus_admit.md)
mit #1436 überein. Alle Angaben sind CPU-Takte.

| Fahrt | Längste Unterbrechung des Hauptprogramms | Größter Abstand zwischen globalen Auswahlmöglichkeiten | Lesealter ab Start, gemessen | Timer0-Überlauf bis Quittung | Erstes geändertes Byte bei freiem Empfänger, obere Grenze |
|---|---:|---:|---:|---:|---:|
| steady | 5.069 | 643 | 719 | 854 | 1.071 |
| pause | 5.069 | 674 | 658 | 893 | 1.070 |
| aligned | 5.295 | 674 | 817 | 884 | 1.029 |
| fault | 5.022 | 647 | 820 | 857 | 1.155 |
| ack | 5.293 | 674 | 752 | 804 | 982 |
| gap | 5.298 | 651 | 747 | 896 | 1.143 |

Der [Vergleich aller gleitenden Zeitfenster](solo_focus_cpu.py)
findet in jedem Abschnitt von 16.384 Takten mindestens 801 Takte
für das Hauptprogramm. Er zählt von N15 bis vor die letzte
Positionsabfrage N230. Eine unabhängige Belegung jedes einzelnen
CPU-Takts bestätigt die Minima. Bei der längsten Unterbrechung
in gap stehen 4.045 Takte für Timer1 selbst, 597 für PWM und ADC
und 656 für verschachtelten Empfang. Das Hauptprogramm ist somit
länger unterbrochen als die RX-Bedienung. Die gemessenen Lesealter
und Überlaufzeiten enthalten den Start. Für die Auswahlmöglichkeiten
beginnt die Zählung erst bei 120.503.505 vor N15.

## Erstes neues Byte bei leerer oder noch laufender Bewegung

Die [N58-Grenze](solo_focus_admit.md) von 1.070 Takten bei bis zu
zwei Sekunden zusätzlicher Pause gilt auch in der nativen Messung.
Beim [Wiederanlauf mit 17 Restbytes](solo_restart_gate.md) bestätigt
die Zeitzerlegung erneut 6.698 Takte eigener Vordergrundarbeit.
Die Bedingungen für die [beiden Sechserfolgen](solo_restart_six.md)
bleiben getrennt.

Bei ack bzw. gap läuft die Bewegungsqueue 173,914 bzw. 137,467 ms
nach Ende des ersten `wait` leer. Der native Versuch deckt die erste
neue Ankunft von einer sofortigen Antwort auf das erste `wait` bis
zur Modellantwort 40 µs nach dem zweiten `wait` ab. Dazwischen gab
es im unveränderten Verlauf keine Eingabe. Über 16.005.409 bzw.
16.021.648 mögliche Zeitpunkte des ersten Byteendes genügen höchstens
982 bzw. 1.143 Takte bis UDR0. Die anschließende Verarbeitung kann
den gesamten Ablauf ändern. Diese Rechnung zeigt weder, dass ein
früherer Empfang den Halt vermieden hätte, noch dass jedes Folgebyte
bei anderen Sendefolgen seine Frist einhält.

## Wiederholen

Ab `research/task0032-ports`, Linux, PyPy 3.11.13, CPython 3.12.16
mit NumPy für die dichte Kontrolle, aktive Assertions. Eingaben
[wie bei der Geschwindigkeitsmessung](solo_speed_pair.md#nachprüfung).
Das Zielverzeichnis darf noch nicht existieren. Der erste Lauf mit
sechs parallelen Prozessen verlor den Prozess für gap beim Schreiben
durch Speichermangel. Die übrigen fünf Ausgaben wurden einzeln geprüft.
Für gap wurde die gesamte Fahrt ab Start in einem frischen Prozess
wiederholt. Erst der vollständige, geprüfte Satz ging in die Auswertung
ein. Der Aufrufer startet jetzt höchstens zwei Fahrten gleichzeitig.

```sh
set -eu
pypy3 -B -m joint.solo_native_contours "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$CANDIDATE" "$NATIVE" "$out"
python3 -B -m joint.solo_native_check "$out" --dense > "$out/result"
python3 -B -m joint.solo_restart_gate "$out/aligned" > "$out/gate"
python3 -B -m joint.solo_restart_six "$out" > "$out/six"
sha256sum "$out/result" "$out/gate" "$out/six"
```

| Ausgabe mit LF | SHA-256 |
|---|---|
| result | `906eb26a8c91bcc9b9703fffb9bbe8d1f5955e9a6a04f89c9c6610a4a2c0c79b` |
| gate | `ba0b987ba4925cfc4c9889224c749e6845073e1fa41007eb5c5f835ccc8ee948` |
| six | `7ff622d3ec4854c01b5b092e46e1f9c329280d27f5652f2410609c9b3a03c1e5` |

Die zusätzlichen Beobachtungen von [E-Übergaben und M400](../advance/solo_finish.md)
sind auf Arduino #3000 erhoben. Die native Rohspur enthält die
Flanken und Interruptzeiten, aber keine gesonderten Beobachtungen
an den internen M400-Adressen. Keine Hardwareprüfung.
