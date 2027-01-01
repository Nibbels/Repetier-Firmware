# M400 · Spätestens die zweite Freigabe genügt

**Auch bei wechselnder Z-Freigabe können höchstens vier Aufrufe von
`drain()` noch einen offenen Gegenschritt sehen.** Die vier Aufrufe
schließen den ersten ein. Die zweite Freigabe reicht in jedem Fall
zur Richtungswahl. Ist sie nötig, darf der Abstand zur ersten
beliebig groß sein. Dafür gibt es ohne Zusatzbedingung keine
Zeitgrenze. Abgelehnte Z-Prüfungen zählen nicht als Aufruf.

RF2000-X44 `c48c392c0f0d8cd2fa074e57079126c48d5ed70c`, Arduino
#3000 und Native #1436. Bei festem I von 36 bis 40, Advance aktiv,
Vorhalt null, gesunder Transport, keine weiteren Aufträge oder
Störungen und [regulärem M400](drain_gate.md) einschließlich
Timer1-Zulassung. Die Uhren laufen, ein fälliges Flag bleibt bis
zur Auswahl sichtbar. Hier ist **keine Interpolation erforderlich**.

## Mindestdauer zweier periodischer Durchläufe

Die erste zulässige Prüfung setzt das Entleerungsbit. Hat die
aktivierte Uhr noch einen gespeicherten Wartewert, wird dieser
unter den [Voraussetzungen für den ersten Transportaufruf](drain_mesh.md)
bereits vor `0x9e20` im ersten Durchlauf verarbeitet. Die nächste
Fälligkeit erreicht der Vergleich spätestens nach 42 × 64 = 2.688
CPU-Takten. Das gilt auch bei bereits leerem Restwort.

Im Zustand `Processing` ist der Aufruf von `keepAlive` bei
`0x9e50` zwingend. Der DMS-Dienst gelangt bei Terminalstatus null
über `0x90b4`. Der [Prüfer](drain_rounds.py) berechnet die
Mindestwege ab diesen Bedingungen wie im [Mesh-Fall](drain_mesh.md).
Die kleinsten angesetzten Kosten betragen für die Transportprüfung
122, DMS 267, Anzeige 70, Keepalive 34, Eingabeprüfung 22,
Temperaturdienst 15, Scanarbeit 14 und die Abfragen der beiden
Tick-Marker jeweils 10 CPU-Takte. Daraus folgen ohne die Arbeit
der Wartefunktion selbst folgende Untergrenzen.

| Abschnitt bis zur Rückkehr zu `0xa03c` | CPU-Takte |
|---|---:|
| Erster Durchlauf ab `0x9e20` | 1.305 |
| Zweiter Durchlauf ab Eintritt bei `0x9df2` | 1.452 |
| Zusammen | 2.757 |

Damit hat der nächste Dienst **ohne** Wartewert vor der zweiten
erneuten Prüfung stattgefunden. Liegt das Flag bei der Rückkehr noch
an, erzwingt die [offene Stelle](drain_gate.md) die Auswahl vor CLI.
Wenn COMPA schon beim ersten Aufruf mit Restwort null aktiv ist,
reicht sogar ein Durchlauf bei anliegendem Flag oder einem Abstand
`uint8_t(OCR0A - TCNT0)` von 0 bis 21, denn 22 × 64 < 1.452.
Beim Abstand 22 reicht diese Rechnung allein nicht mehr.

## Aufrufe und Fristen

* Bleibt die Freigabe bei der nächsten Prüfung erhalten, wählt COMPA
  vor der übernächsten Prüfung DIR. Wird die Freigabe zurückgenommen,
  war die Richtungswahl entweder schon erfolgt oder die Uhr schaltet
  bis zu dieser übernächsten Prüfung ohne Restwort ab. Jeder danach
  zulässige Aufruf startet frisch und sichert die Richtungswahl vor
  der Folgeprüfung.
* Nach jeder Richtungswahl oder E-Flanke liegen bis zur übernächsten
  Prüfung mindestens zwei volle periodische Durchläufe, selbst wenn
  die Auswahl erst unmittelbar vor der nächsten Prüfung erfolgt.
  Das deckt jeweils den ganzen Abstand zum Folgedienst. Bei passender
  Richtung zählen daher höchstens zwei weitere Aufrufe pro Schritt.
  Aus den bis zu zwei Aufrufen bis DIR und zwei bis STEP folgen vier.
  Liegt DIR vor der ersten erneuten Prüfung, genügen drei.
* Bei einem Betrag n ab zwei ist der Saldo auch nach Widerruf
  ausführbar. Bis zur letzten Flanke zählen ab dem ersten Aufruf
  höchstens 2n + 2 Aufrufe mit offenem Saldo, bei bereits passendem
  DIR höchstens 2n. Anders als beim gehaltenen Gegenschritt können
  hier auch abgelehnte Prüfungen innerhalb dieser Grenzen mitgezählt
  werden. Der erfolgreiche Abschluss kommt noch hinzu.

Für eine Frist gilt zusätzlich der [durchgehende Dienst](drain.md).
Wird die erste Freigabe vor DIR widerrufen, sei Δ die Zeit bis
zur zweiten zulässigen Gelegenheit,
gemessen ab dem ersten Eintritt in `drain()`. Es genügen insgesamt
**max(18.530, Δ + 11.672)** Takte bis STEP. Ohne frühen Widerruf
genügen allein 18.530. Die zweite Gelegenheit wird nur im Fall
einer tatsächlichen Abschaltung benötigt. Das Ende von M400 kann
weiter auf Z und Vordergrundarbeit warten.

Der Prüfer als Modul `parallel.b.drain_rounds` nimmt [dieselben
Archive](drain.md) und setzt die Vergleichsdienste gezielt an
die beschriebenen Stellen. Für 1, 2, 7 und 39 Rückschritte zählt
er je Bild 4, 6, 16 und 80 Aufrufe mit offenem Saldo. Bei Ablehnung
der ersten Wiederholung sind es 4, 5, 15 und 79. Der vorbereitete
Wartewert 40 und die eingefügten Vektoren reizen die logischen
Schnitte aus. Sie belegen weder ein erreichbares Maximum der
Anzahlen im Druck noch eine konkrete Zeitfolge.
