# Solo X44 · E-Puls vor dem verschachtelten TX

**Für alle offenen DMS-Paare reicht bei I = 36 ein regulärer E-Puls, wenn zwischen dem Ende seines COMPA-RETI und der TX-Auswahl höchstens 982 CPU-Takte liegen.** Mit freiem Marker dürfen es 992 sein. Das schließt die Kraftmessung unter den bisherigen [Bedingungen für den laufenden Druck](solo_tx_occupied.md) in den 10.196 untersuchten Timerphasen. Beide Wiederholungen für E und Z bleiben möglich.

## Letzter COMPA vor TX

Im [verknüpften Dienst](solo_tx_final_arm.md) programmiert der Puls ab 0xda80 das Ziel TCNT0 + 37, der Richtungswechsel ab 0xdae8 das Ziel TCNT0 + 41, jeweils modulo 256. Vom Lesen bis einschließlich RETI vergehen 48 Takte. Das nächste Flag folgt auf der Timerflanke nach Gleichheit. Bei laufendem Timer0 im Normalmodus mit Teiler 64 bleiben ab RETI mindestens 37 × 64 + 1 − 48 = 2.321 bzw. 2.577 Takte. Das Ziel muss bis TX erhalten bleiben. Alle dazwischenliegenden CPU-Takte einschließlich anderer Dienste zählen mit.

| TX bis | [Benötigter Abstand ab TX](solo_tx_dms_limit.md) | Seit Puls-RETI höchstens | Seit Richtungs-RETI höchstens |
|---|---:|---:|---:|
| 84 | 1.339 | 982 | 1.238 |
| 74 mit freiem Marker | 1.329 | 992 | 1.248 |

Ein konkreter Fall im verknüpften Timer1 ist die COMPA-Auswahl vor dem NOP bei 0xe7f4. Gibt der Dienst einen regulären Puls aus und gewinnt TX direkt nach dem NOP vor CLI bei 0xe7f6, liegt nur ein Takt dazwischen. Über alle 10.196 Phasen bleiben 2.320 bis 2.383 Takte bis zum nächsten Flag.

## Alternative über den Registerzustand bei TX

Bei gesetztem OCIE0A, freiem OCF0A und gültigem Ziel sei d die Differenz OCR0A − TCNT0 modulo 256. Bis zum nächsten Flag bleiben 64 × d plus die 1 bis 64 Takte zur nächsten Timerflanke. **d ab 21 genügt in jeder betrachteten Phase.** Bei d = 20 genügen mindestens 59 Takte bis zur Flanke, mit freiem Marker mindestens 49. Das trifft in 974 bzw. 2.564 der 10.196 Phasen zu. Die Registerwerte beschreiben denselben Zeitpunkt, keine Folge zeitversetzter Messungen.

## Spätere Freigaben

Der [Prüfer](solo_tx_dms_arm.py) kontrolliert auch die Schreibstellen für OCR0A und TIFR0 vor dem erneuten Setzen von OCIE0A. Ab den elf DMS-Ursprüngen im alten Timer1 liegen bis zum frühesten solchen Zugriff mindestens 30 sichere Auswahlen, bei einem neuen Timer1 mindestens 34. Im Vordergrund gilt weiter der [geschützte Queue-Test](solo_tx_foreground.md). Die Prüfung benötigt nur sieben Auswahlen bis zur ersten Empfangslücke. Spätere Freigaben sind zulässig. Die bisherigen Bedingungen für den autonomen Abstand bei I = 36, gültige Objekte und alleinige Timerbesitzer gelten weiter.

Mit aktiven Assertions nach der [DMS-Grenzprüfung](solo_tx_dms_limit.md) ausführen. Die zwei Eingaben entsprechen [solo_tx_final_arm.py](solo_tx_final_arm.py). Der Fall vor 0xe7f6 belegt einen lokalen Befehlsweg. Ob der gesamte Ausgangszustand einschließlich Hostphase tatsächlich auftritt, bleibt offen. `releaseProof=False`.
