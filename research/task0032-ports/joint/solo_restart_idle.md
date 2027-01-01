# X44 · Welche E-Arbeit beim Wiederanlauf noch möglich ist

**Beginnt die erste neue Übertragung frühestens beim Leerstand,
ist der letzte E-Puls in allen vier Fällen vor dem ersten Byteende
erledigt.** Bis zur nächsten Bewegung kann unter den folgenden
Bedingungen höchstens ein leerer E-Dienst folgen. Damit entfällt
die für den [vorbereiteten Byteverlust an der Heizfreigabe](wait_powered.md)
nötige Überlagerung mit einem E-Schritt. Dazu muss weder der
Zeitpunkt der nächsten Statusausgabe noch ein fester Abstand
zwischen TX und RX vorausgesagt werden.

## Vom Leerstand bis zum ersten geänderten Byte

Zeitnull ist das Herabsetzen der Bewegungsbelegung auf null mitten
im Auftrag. Der [Prüfer](solo_restart_idle.py) bindet Rohspur und
die [zusätzlichen E-Beobachtungen auf Arduino #3000](../advance/solo_finish.md)
jeweils über ihre Prüfsumme. Alle Zeiten sind CPU-Takte.

| Fall | Rückkehr vom E-Puls | Frühester abgedeckter Start | Rückkehr vom leeren Dienst im Original | Erstes neues Byteende im Original |
|---|---:|---:|---:|---:|
| pause | 471 | −168 | 2.968 | 10.353.919 |
| aligned | 471 | −168 | 2.968 | 10.011.938 |
| ack | 468 | −171 | 2.946 | 13.223.419 |
| gap | 469 | −170 | 2.988 | 13.822.813 |

Für jede Zeile bleibt die Vorgeschichte bis zur Rückkehr vom
Pulsdienst erhalten. Der Empfänger ist leer, ältere Bytes sind
gelesen. Im UART-Modell wirkt ein neu beginnender Rahmen dann erst
nach 640 Takten auf die CPU. Für eine Rückkehr bei r reicht ein
Start ab r + 1 − 640. Einen gleichzeitigen Abschluss rechnen wir
nicht an. Die Aussage gilt bis zum ursprünglichen Start, jeweils
einschließlich. Der Start darf also auch **168 Takte vor dem
Leerstand** liegen. Bei früherem Eintreffen sind der Leerstand
selbst und der letzte Puls neu zu beurteilen.

## Warum der noch eingeschaltete Timer keinen Schritt ausgibt

1. Beim Leerstand steht ein Rückschritt aus. Bei der Rückkehr
   vom Puls liegen Saldo, Vorhalt und Restzeit auf null. Richtung
   rückwärts, Advance aktiv, Intervall 36, keine Entleerung, TIMSK0
   gleich 7. Die Grundbuchungen und die vorzeichenbehafteten
   Flanken stimmen mit 163, 163, 145 bzw. 124 überein. Das ganze
   Intervall ist [im Vergleichstermin enthalten](../solo_auto_cooldown.md).
2. Im regulären [Leerlauf](../solo_adc_idle.md) kann die Entspannung
   einen Vorhalt nur zurücknehmen. Auch `drain()` ändert bei beiden
   Salden null den Auftrag nicht. Für die [Schreibstellen](wait_writers.md)
   gelten die normalen Besitzbedingungen, unveränderte Einstellungen
   und ein intakter Timer. Zulässig sind Empfang, Berichte wie M105,
   Heizregelung und Z-Korrektur. Keine Pause per Bedienung, Störung,
   Direktfahrt, Fremdzugriffe oder Werkzeugwechsel. Die Aussage endet
   spätestens bei erneuter Bewegungsaktivierung. Schon ein neuer
   Vorhalt kann einen E-Auftrag erzeugen.
3. Der verbliebene [leere COMPA](wait_reverse.md) braucht bei freien
   Schutzprüfungen 145 Takte. Er schaltet den Kanal ab. Im Original
   ist TIMSK0 dann 5 und bleibt es bis zur ersten neuen Grundbuchung.
   Für verschobene Ankünfte wird die Zeit seiner Abschaltung aus der
   Tabelle nicht vorausgesetzt.

## Empfang an der Heizfreigabe

Es geht um eine TX-Auswahl bei `0xec26` in Timer1 vor der Heiz-CLI
`0xe438`, bei weiter leerer Queue. RX ist anfangs frei, das erste
Byte endet 1 bis 84 Takte nach Auswahl noch während TX, weitere
frühestens alle 640 Takte. Ein TX, der dieses Byteende überdeckt,
kann den alten E-Puls nicht unterbrochen haben. Dessen COMPA sperrt
TX bis zur Rückkehr. Die [gemeinsamen 10.196 Timer0-Phasen](progress.md),
die [freie Heizprobe](wait_grant.md), die Besitzer- und Flagbedingungen
sowie die Grenzen der jeweiligen Timer1-Wege gelten weiter.

* **Z ausgeglichen.** Mit den [Bedingungen für den kurzen neuen
  Timer1-Eintritt](wait_clear.md) einschließlich Restwort null und
  freiem Vergleichsflag sind es bis zur ersten Lesung höchstens
  1.143 Takte, bis zum Ende von RX2 höchstens 1.276. In den vier
  Originalen ist Z beim Leerstand jeweils ausgeglichen.
* **Z noch offen.** Für den [leeren Queue-Weg mit Zukunftstermin](wait_vacant.md)
  genügen mit dem leeren COMPA höchstens 84 + 595 + 392 + 145 + 2 + 33
  = **1.251 Takte** bis zur ersten Lesung. RX3 wird bei fortlaufendem
  Rückstau spätestens bei 1.386 ausgewählt und bis 1.468 beendet.
  Damit reichen bei diesem E-Zustand 1.387 Takte bis zum nächsten
  Timer1. Gemäß der [Fristrechnung](wait_deadline.md) genügen
  C ≤ 1.609 und B + C ≤ 4.611 für TCNT1 und gespeicherte Z-Zeitbasis
  bei TX. Die vier Takte Unsicherheit sind enthalten. Auch der
  längere Rückweg erreicht die Terminprobe vor der Fälligkeit,
  denn 84 + 610 < 1.387. Die vorbereitete Heizprobe nach Z-Puls
  hat C ≤ 695 und B + C = 89. Ein tatsächlicher Wartezweig oberhalb
  der Z-Schwelle ist getrennt zu prüfen.

Die 1.251 Takte sind eine bedingte Obergrenze für diese Überlagerung.
Sie sind keine Messung eines Z-Rests in den vier Fahrten. Die Aussage
endet an der ersten Empfangslücke. Andere Phasen, bereits laufender
Nachschub vor dem genannten Zeitfenster und eine neu aktivierte
Bewegung bleiben offen. Die [native Rohspur](solo_native_contours.md)
stimmt überein. Die internen E-Zustände wurden auf #3000 geprüft.

## Nachprüfung

Ab `research/task0032-ports` erhält das Python-Modul
`joint.solo_restart_idle` mit aktiven Assertions und NetworkX 3.4.2
den Quellstand `c48c392c` und das [Ausgabeverzeichnis von
advance.solo_finish_run](../advance/solo_finish.md#geltungsbereich-und-nachprüfung).
SHA-256 der sortierten JSON-Zeile mit LF
`99135e71733c86af9221b2a030a128607793151e472ad5441c7d63569db54e66`.
Die [Gegenproben](solo_restart_idle_test.py) prüfen die Übergabe,
Grenzgleichheit, Timerbedingungen und Reihenfolgen bis zur Lücke.
