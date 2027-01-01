# X44 Solo · ADC und erster Timer3-Überlauf im Schichtpiloten

Der [Prüfer](reloc_adc.py) ergänzt [A ab 17](reloc_17.md) um den Start
aus [D](https://github.com/Nibbels/Repetier-Firmware/blob/b4158e80e21b34e494b738421eeeebc49d2b100c/research/task0032-ports/parallel/d/adc_start.md)
und die dortige [Bedingung für eine Quittierung](https://github.com/Nibbels/Repetier-Firmware/blob/b4158e80e21b34e494b738421eeeebc49d2b100c/research/task0032-ports/parallel/d/b_once.md).
Er prüft den lokalen Piloten mit ELF-SHA-256
`9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375`.
Im normalen Startweg ist ein separater unbekannter Vorlauf für TOV3
entbehrlich. In allen sechs vorhandenen Profilen lässt sich außerdem
ableiten, dass COMPB (B) den ersten und den ersten unter beiden
Heizfreigaben eintretenden Überlauf selbst quittiert. Alle Zeiten
sind CPU-Takte.

## Vom Start zur ersten Veröffentlichung

Vorausgesetzt sind der geordnete Eintritt in die geprüften Blöcke von
`main`, das [Startmodell](../../joint_start.py) mit intaktem /64-Raster
von Timer0, die Interrupt-, Speicher- und Betriebsbedingungen aus
[reloc_timer](reloc_timer.md) und die jeweiligen E-Bedingungen. Der
warme ADC bleibt aktiv, mit Einzelwandlungen von höchstens 14 × 128.
Keine fremden Zugriffe, ungültigen Zeiger, Rücksetzungen, verlorenen
Ergebnisse oder Eingriffe in die Vorteiler.

* TIMER0 und TIMER1 sind anfangs maskiert. OCR0B erhält bei `0x5a12`
  den Wert 64. Auf ADEN bei `0x5ac4` folgen Nullsetzen des Zählers
  bei `0x5ef4`, Dummy-Start mit 0xd7 bei `0x5f4a`, Warten auf ADSC=0,
  ADCL vor ADCH, Wahl von Kanal 13 und Start der warmen Messung bei
  `0x5f8c`. Damit läuft sie beim ersten wirksamen B bereits oder ist
  fertig. Die erste B-Abfrage muss noch kein Ergebnis vorfinden.
* Ab CLI `0x6112` wird Timer3 gesperrt, angehalten, im Normalmodus
  auf null gesetzt und einschließlich der Vergleichsregister
  initialisiert. Zeitnull ist das Ende des OUT TIFR3 bei `0x6146`.
  Der Start /256 bei `0x614a` endet drei Takte später. Das erste
  neue TOV3 kann frühestens bei 3 + 65.535 × 256 + 1 = **16.776.964**
  eintreten. Der Anfangswert von Timer3 vor dieser Initialisierung
  geht nicht in die Rechnung ein.
* Bis einschließlich OUT TIFR0 bei `0x616c` vergehen 19 eigene Takte.
  Nach SREG-Wiederherstellung bis einschließlich CLI bleiben neun
  mögliche Auswahlstellen. B und Timer1 sind noch gesperrt, die
  übrigen Dienste verschachteln sich hier nicht und kosten höchstens
  262 einschließlich Eintritt. Bis zum Löschen von OCF0B genügen
  19 + 9 × 262 = 2.377. B wird bei `0x6174` unter CLI freigegeben,
  Timer1 erst bei `0x619e`. Das noch feste OCR0B erlaubt alle Abstände
  1 bis 16.384 bis zum nächsten sichtbaren Flag. Ein bei Gleichstand
  verbleibendes Flag käme früher. Das erste liegt spätestens bei
  **18.761**.
* Der unverfeinerte B-Graph hat 17.013 Zustände. Jeder Weg passiert
  die ADC-Prüfung bei `0x2b88e`. Bei Übernahme folgen ADCL, ADCH,
  Zählerprüfung und entweder Erhöhen oder Veröffentlichung. Jeder
  Veröffentlichungsweg prüft zuerst TOV3 bei `0x2b6cc`. Jeder
  Synchronisierungsaufruf quittiert mit 1 bei `0x2aa72`. Auf das
  Setzen von Ready folgt der Beobachtungspunkt `0x2b972`, dann der
  Zählerreset bei `0x2b97a`. Jede Übernahme startet bei `0x2b9b6`
  neu. Das sind die ADC-Veröffentlichungen, einschließlich der ersten
  noch ohne gültigen Heizstempel.

Der ungekürzte Rumpf kostet höchstens 1.557. Von einem fristgerechten
Flag bis zur nächsten abgeschlossenen Wandlung reichen
4.032 + 1.567 + 1.792 = 7.391 < 8.192. Spätestens jeder zweite B
übernimmt. Nach 64 fristgerechten B liegen mindestens 32 Übernahmen
und eine Veröffentlichung vor. Bis zum Ende des nächsten fristgerechten
B reichen ab dem ersten dieser Flags 64 × 4.096 + 4.032 + 1.567 =
267.743. Ab Zeitnull sind es **286.504**. Selbst 4.090 fristgerechte
B passen vor das früheste neue TOV3. Danach genügt für jeden weiteren
B die vorige Veröffentlichung im jüngsten 64er-Fenster. Seither passt
höchstens ein neuer Umlauf. Für den ersten möglichen OCR0B-Fehler
betrifft diese Rechnung nur verdrängende, bereits fristgerechte B.
Der Ziel-B bekommt separat 112 bis OCR0B. Die Überlaufrechnung von
Timer0 folgt erst nach diesem Schritt.

## Welche B quittieren in den sechs Pilotprofilen?

Der Timer3-Start liegt bei 10.324.339, das OCF0B-Löschen bei 10.324.355,
das erste Flag bei 10.329.600 und die erste ADC-Veröffentlichung in
B32 bei 10.456.925. Die [bestehende Profilprüfung](reloc_17_profiles.py)
kontrolliert das Raster und jede 32. Veröffentlichung. Hier kommen die
ersten Umschläge ohne und mit beiden Freigaben hinzu. Jeder liegt nach
der Rückkehr aus dem vorigen B und 1.280 Takte vor dem nächsten B-Flag.

| Umlauf | TOV3 | B | TIMSK3 | OUT OCR0B bis Veröffentlichung | Obergrenze ohne Quittung |
|---|---:|---:|---:|---:|---:|
| 1 | 27.101.440 | 4.096 | 0 | 302 | 292 |
| 7 | 127.764.736 | 28.672 | 6 | 401 | 339 |

Die Quittung ist **aus der Dauer abgeleitet**. Der Mitschnitt enthält
keinen eigenen Zeitpunkt für das OUT TIFR3. Der Prüfer berechnet den
längsten Pfad zwischen `0x2b764` und `0x2b972` ohne das OUT an
`0x2aa72`. Selbst das Schreiben von OCR0B wird mitgezählt. Er verwendet
die Kantendauern des verknüpften Graphen. Beide B laufen maskiert.
Die privaten Zähler starten entsprechend CRT und HAL. Die alte
Heizphase ist jeweils 254, die B-Nummer modulo 125 ist weder 0 noch
62, modulo 391 weder 0 noch 196, modulo 39 ungleich 0. Daher entfallen
Heizrahmen, Kompensation und die betreffenden periodischen Zweige.
Das Überlaufbit bleibt bei den Freigaben unberührt. `0x2bda4`
schreibt nur 2 oder 4. Ein erneuter Versuch der Timer3-Abfrage
würde bei unterstellter fehlender Quittung ein neues TOV3 während
dieses B verlangen.

Im ersten Fall könnte ein freies TOV3 beim ersten Test nur durch
frühere Synchronisierung nach dem Umlauf erklärt werden. Bis dahin
bleibt TIMSK3 null. Damit ist `heaterClockContinuity()` falsch und
`0x2aac4` löscht `heaterBatchValid`. Nur eine Veröffentlichung könnte
das Bit erneut setzen. Zwischen Umlauf und diesem B liegt keine.
Daher entfällt dann auch `0x2b910`. Auf dem siebten Umlauf fällt
diese Einschränkung weg. Beide Freigaben sind aktiv. Die letzten
beiden OCR3-Werte passen zu den CLI-Fenstern und haben bis nach
B-Ende mehr als vier Ticks Reserve. Daraus folgt keine durchgehende
High-Phase beider Pins. Die ersten positiven Freigaben liegen zwischen
dem sechsten und siebten Umlauf.

## Bedingte Fristen im laufenden Betrieb

Die Zeitfenster stammen aus [A für 17 bis 254](reloc_17.md) und
[A für 18 bis 254](reloc_timer.md), jeweils einschließlich der dort
verlangten positiven Reststücke. Der Prüfer nutzt die additiven 112
bis OCR0B in jeder Obergrenze. Das ergibt 3.967 − 112 bzw. 3.955 − 112
bis zur Auswahl. Die zugehörigen Überlaufgrenzen sind 15.851 und 15.991.
Die Zeitrechnung aus [D](https://github.com/Nibbels/Repetier-Firmware/blob/b4158e80e21b34e494b738421eeeebc49d2b100c/research/task0032-ports/parallel/d/wrap.md)
liefert für die neuen Preise folgende Grenzen.

| CPU-Takte | Ab 17 mit einer Quittung höchstens | Ab 18 ohne diese Bedingung |
|---|---:|---:|
| B-Flag bis RETI | 4.847 | 4.975 |
| Abstand gleicher ADC-Kanal | 791.279 | 791.407 |
| Alter des neuesten abgeschlossenen Heizstempels beim Lesen | 1.053.423 | 1.053.551 |
| Reserve bis zur Altersprüfung, mindestens | 546.577 | 546.449 |
| Timer3-Vergleich bis beide Ausgänge low | 8.302 | 8.290 |
| Timer5-Vergleich bis beide Ausgänge low | 529.391 | 529.519 |

Eine Charge belegt höchstens 64 B-Raster. Für drei Kanäle genügen
drei Chargen zwischen gleichen Kanälen. Der Heizstempel entsteht am
Beginn der Charge. Beim Lesen der neuesten abgeschlossenen Probe reichen
vier Chargen plus einmal die Verzögerung bis RETI. Die Grenze ist
6.250 × 256. Die Ausgänge setzen zusätzlich die P0-Annahmen voraus.
Ein aktiver Timer3-Vergleich bleibt sichtbar und freigegeben. Ab
Auswahl genügen für den geprüften Pfad über `0x2b750` höchstens 95 bis
PB4 und PE2 low. Für Timer5 bleiben Fortschritt gesperrt und Überwachung
aktiv. Beim nächsten Heizrahmen prüft `0x2b7a6` den Fortschritt vor
jedem Einschalten. Die Phase steigt um zwei. Bezahlt werden 256 für
Sichtbarkeit, dann das erste strikt spätere Flag bzw. bis zu 128
Raster bis zum Rahmen und dessen Bearbeitung. Gültige Reservierung,
rechtzeitiger Verbrauch, reale Temperatur, physische Abschaltung,
Gesamtstart und Freigabe bleiben getrennt. Kein CI-Paarbeleg.

## Wiederholung

Ab `parallel/a` mit aktiven Assertions, CPython ab 3.11 und NetworkX
3.4.2. Benötigt werden der Schicht-Checkout, das lokale X44-Verzeichnis,
das geprüfte AVR-Objdump und die vorhandenen sechs Pilotprofile. Der
Lauf erzeugt keine neue Kontur. Fünf veränderte Befehle und Gleichstand
der ADC-Grenze werden abgewiesen. SHA-256 der sortierten JSON-Zeile mit LF
`a3ebd3a42742f4e351aa0a169b65c4891c72721fae35d1eb648da84566f00dd2`.

```sh
python3 -B reloc_adc.py "$CHECKOUT" "$X44_DIR" "$OBJDUMP" "$PILOT_CAPTURE_DIR"
```
