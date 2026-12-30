# X44 · Welche Abschaltungen eine innere X-Flanke unterbrechen kann

**Beim Paar `0xe802 × 0x27812` bleibt im geprüften V2-Profil für die
volle Abschaltung allein der Transportaufruf bei `0x711a`.** Für ihn
reichen 677 Takte von CLI bis einschließlich des ersten Befehls nach
der SREG-Wiederherstellung. Bei ungeteiltem Auftrag, den unten genannten
Zählerbedingungen und TX bis 84 erfolgt das erste Lesen von UDR0 bis
Takt **1.277**. Der Ausschluss des Diagnosespeichers gilt auch außerhalb
dieses Profils.

Es gelten Arduino #2995, der [lange innere X-Schritt](wait_activepath.md)
und die [Betriebsbedingungen](wait_activecut.md) einschließlich gültiger
Queue, intakter Objekte, Register und Stapel, der geprüften Schreiber
und regulärer Initialisierung ohne Neustart. Das erste Byte endet während
TX ohne früheren Rückstand, die Byteenden liegen mindestens 640 Takte
auseinander. Die Aussage endet an der ersten Empfangslücke. Die 10.196
gemeinsamen Phasen lassen COMPB und Überlauf erst ab 1.532 zu. I = 36,
höchstens ein COMPA bis 231 Takte, keine Neufreigabe, kein zusätzlicher
Timer3-Fehlerdienst und kein weiterer Störfall.

## Die fünf Aufrufstellen

Der [Prüfer](wait_activedirect.py) verfolgt im Timer1 die Queue-Abfrage,
die X-Flanke, die Freigabe des Platzes und den Besuch von `0xe802`
gemeinsam. Nach X verlangt dieser Weg bei `0xebec` einen positiven
Zähler. Der alte Aufruf gibt den Platz bis RETI nicht frei. Ohne X
findet der Prüfer auch Wege mit Freigabe. Seit der letzten Erhöhung
bei `0x17076` muss der Zähler durchgehend positiv sein.

Für eine volle Abschaltung muss das Terminalbyte vorher null sein.
Die Werte 1 bis 6 sperren die Aufnahme, bei 7 entfällt die lange
Abschaltung. Der Übergang zu 8 erzwingt im selben Vordergrund die
Leerung bei `0x3309c`. Die Werte 9 und 10 setzen 8 oder 9 voraus.
Kein betrachteter Schreiber stellt null wieder her. Eine erneute
Veröffentlichung würde ihrerseits null verlangen.

| Aufruf | Grund | Bedingung für die volle Abschaltung |
|---|---|---|
| `0x363fa` | Diagnosespeicher | Bei durchgehend belegter Queue ausgeschlossen |
| `0xbf26` | M109 oder M190 | [Warten auf die leere Queue](heatwait.md) schließt diesen Weg aus |
| `0xbfac` | M116 | Verlust mindestens eines zuvor beobachteten Heizkanals |
| `0x115f0` | Transport während Mesh-Dienst | Freier Übertragungsrahmen, gültige Einstellungen und erkannter Transportfehler |
| `0x711a` | Regulärer Transportdienst | Erkannter Transportfehler |

**Diagnosespeicher.** Vor der letzten Veröffentlichung ist ein normaler
Schleifendurchlauf ab `0x36408` nötig. Ein aktiver Mediendienst kann
keinen Platz veröffentlichen. Die Abfrage am Schleifenkopf entscheidet
anhand von Medienphase `0x1700`, Meldebit `0x04bf` und Schreiberfehler
`0x178e`. Bei Phase null wird ein neuer Schreiberfehler bereits vor der
Verzweigung zum Stopp als gemeldet gespeichert. Phase 1 darf dagegen
trotz Schreiberfehler zur normalen Arbeit weiterlaufen.

Der einzige abschließende Diagnosedienst liegt hinter der letzten
Veröffentlichung des Durchlaufs. Er prüft bei freiem Terminalbyte die
Queue bei `0x8c0e` und kehrt bei Belegung vor der Medienarbeit zurück.
Keines der drei Felder kann sich bis zur nächsten Abfrage ändern.
Auch eine aufgeschobene Aufnahme in Phase 1 bleibt damit aufgeschoben.
Der Prüfer kontrolliert 16 Kombinationen aus den Phasen 0, 1, 2 und
255 und beiden Wahrheitswerten der zwei übrigen Tests. Alle Phasen ab
2 folgen derselben Verzweigung.

**M116.** Im letzten periodischen Dienst muss mindestens eine dieser
fünf Stellen erreicht werden. Jede einzeln öffnet im Graphen wieder
einen Weg zu einem Sollwertschreiber.

* Eine ausgeführte Bedienaktion bei `0x15700` oder der Scanweg ab
  `0x321fa`. Die normale Bedienroutine und die Scanabfrage bleiben erlaubt.
* Die tatsächliche Pausenabsenkung bei `0x33322`.
* Die Ablehnung eines ungültigen Sollwerts bei `0x2bd1c` oder einer
  ungültigen PID-Kalibrierung bei `0x2bd2e`.

Die [Queue- und Phasentests](heatwait.md) und die
[Prüfung der Sperrbits](heatwait_duty.md) schließen im betrachteten
Dienst die übrigen Wege aus. Ein möglicher Schreiber belegt noch
keinen Teilnehmerverlust. Bei Verlust von Hotend, Bett oder beiden
bleiben die Grenzen 783, 754 bzw. 730 mit den
[Markerbedingungen für TX bis 74](heatwait_marker.md).

**Transport.** Beide Aufrufer benötigen bei `0xf152` einen Fehler beim
blockierenden Senden, mindestens eines der unteren sieben Verlustbits
oder Wiederholungsphase 4. Bit 7 allein genügt nicht. Von acht
Aufrufen des Mesh-Dienstes setzt nur `0xadc2` das Argument für einen
aktiven Rahmen. Dieser Aufruf überspringt den Stopp. Ohne die drei
Fehlermerkmale entfällt auch der reguläre Transportweg.

## Geprüftes V2-Profil

Beginn am ersten äußeren Schleifenkopf `0x36304` mit leerer Queue,
Bett-Sollwert und Bettanforderung null, ohne laufende Selbstkalibrierung.
Bis zur betrachteten Stelle keine ausgeführte Bedienaktion bei
`0x15700` und kein aktiver Scan auf dem Zweig nach `0x321fa`. Der
Prüfer lässt `slowAction` und die Abfrage auf Scanarbeit im Graphen.

Die beiden ASCII-Blöcke aus [wait_job.py](wait_job.py) umfassen G28,
M104 S210, M105, die beiden G1 nach Z0,2 und X9,4, M400, M114 und
N14 M110. Nach den 256 binären G1 prüft er auch die letzten drei
Pakete mit M400, M114 und M104 S0 einschließlich Prüfsummen. Am
Dispatcher dürfen ausschließlich M104, M105, M110, M114 und M400
ankommen. Die G-Zweige bleiben im Graphen offen. Dass kein Empfangs-
oder Dekodierfehler einen anderen M-Befehl einschleust, bleibt
Voraussetzung. Transportfehler sind weiterhin erlaubt.

Im verknüpften Graphen entfallen beide Heizwarteaufrufe und der
Mesh-Transportweg. Auch die Einstellungs-CLI `0x1168a` ist unter
diesen Bedingungen nicht erreichbar. Die vier verbleibenden Aufrufe
des Bettsetzers übergeben null. Der direkte Aufruf bei `0xab1a`
adressiert das Hotend. Eine Anforderung null bleibt im Bettsetzer
null. Der [einzige mögliche positive PID-Aufruf](heatwait_duty.md)
verlangt einen aktiven Sollwert. Damit bleibt die Bettanforderung
null, auch wenn am Hotend geheizt wird. Es gilt die
[Grenze von 677 Takten](wait_activecut.md) ohne weitere Einschränkung
der Heizfristen, E-Richtung oder DMS-Beobachtung.

## Zeit bis zum Lesen

Alle Zeiten zählen ab TX-Auswahl. Für den kurzen Ausgang ohne volle
Abschaltung reichen bis zur zweiten RX-Rückkehr 1.094 Takte.
Bei voller Abschaltung ist COMPA gesperrt. T bezeichnet die nächste
Timer1-Auswahl, D3 das dritte Byteende, C den TCNT1-Wert bei TX und
B die vorzeichenbehaftete Z-Zeitbasis. Die beiden Zählerspalten
liefern zusammen eine hinreichende Bedingung für T unter den
[CTC- und Flagbedingungen](wait_resume.md).

| Alter Timer1-Rest | T ab | C bis | B + C bis | D3 ab | RX2-Auswahl bis |
|---|---:|---:|---:|---:|---:|
| 483, Z-Frist und D unter 65.280 | 1.245 | 1.751 | 4.753 | 1.280 | 1.477 |
| 487, Z-Frist | 1.249 | 1.747 | 4.749 | 1.282 | 1.481 |
| 501, voller Rest | 1.263 | 1.733 | 4.735 | 1.296 | 1.495 |

Die erste Zeile liefert 84 + 483 + 677 + 33 = 1.277.
Der [Folge-Timer1](wait_terminal.md) darf bereits nach der ersten
Auswahl gewinnen. Selbst dann liegt die zweite Auswahl mit bis zu
149 + 82 + 2 weiteren Takten noch vor 1.532. Die
[Folgerechnung](wait_activewire.md) berücksichtigt beide übrigen
Timerdienste. Bei der stärkeren T-Frist 1.465 endet die dritte
RX-Rückkehr schon bis 1.492. In Zeile zwei und drei ist bei
lückenloser Übertragung ein erstes Byteende ab Takt 2 bzw. 16
hinreichend. Die [Gegenproben](wait_activedirect_test.py) prüfen
jede Grenze auch einen Takt früher.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions, NetworkX 3.4.2,
Quellstand `1b16d032` und Arduino-Archiv #2995. Liegen die 200
geprüften Sketch-Dateien getrennt, darf als drittes Argument das
Elternverzeichnis von `Repetier` angegeben werden.

```sh
python3 -B -m unittest joint.wait_activedirect_test
python3 -B joint/wait_activedirect.py "$SOURCE" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile einschließlich LF
`c6bb2f670be6d56d1ecd664d63add9e4d152c398c6f4e4899c78c782ac35eeab`.
Das Ergebnis ist an die angegebenen Bedingungen gebunden. Die allgemeine
Paarliste bleibt unverändert. Keine Hardwarefreigabe.
