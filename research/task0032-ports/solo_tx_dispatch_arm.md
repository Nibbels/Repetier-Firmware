# Solo X44 · Timerzustände für den Empfang nach dem Aufwärmen

**Ein E-Puls unmittelbar vor dem Senden genügt bei I = 36 in beiden Fällen der [Queue-Übernahme](solo_tx_dispatch.md).** Für den Fall mit offener Z-Korrektur dürfen vom Ende des Puls-RETI bis zur Auswahl des verschachtelten TX höchstens 897 Takte vergehen, bei freiem TX-Marker höchstens 907. Die weiteren Bedingungen der jeweiligen Zeile bleiben notwendig für diese Rechnung.

## Aktiver Vergleich

Der [Prüfer](solo_tx_dispatch_arm.py) wiederholt die verknüpfte Rechnung für beide Fälle und kombiniert sie mit dem [vorhergehenden E-Dienst](solo_tx_dms_arm.md). Bei normalem Timer0, intakter Uhr und erhaltenem Ziel bleiben nach einem Puls ab RETI mindestens 2.321 Takte bis zum nächsten Flag, nach einer Richtungswahl 2.577. Bei bereits aktivem und gültigem Vergleich mit freiem OCF0A lässt sich alternativ direkt der Abstand d zwischen OCR0A und TCNT0 bei TX in Timer-Ticks modulo 256 verwenden. Das nächste Flag folgt nach 64 × d plus den 1 bis 64 Takten bis zum nächsten Timer-Tick.

| Fall | TX bis | Erste Auswahl ab | Seit Puls-RETI höchstens | Seit DIR-RETI höchstens | d für jede Phase | Ein Tick weniger ab Restzeit | Passende Phasen dabei |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ohne Timer3-Synchronisierung | 84 | 1.424 | 897 | 1.153 | 23 | 16 | 7.811 |
| Ohne Timer3-Synchronisierung | 74 | 1.414 | 907 | 1.163 | 23 | 6 | 9.401 |
| Mit möglicher Synchronisierung und ausgeglichener Korrektur | 84 | 1.369 | 952 | 1.208 | 22 | 25 | 6.380 |
| Mit möglicher Synchronisierung und ausgeglichener Korrektur | 74 | 1.359 | 962 | 1.218 | 22 | 15 | 7.970 |

Alle Zeiten außer d sind CPU-Takte. Die letzte Spalte zählt die passenden Phasen unter den 10.196 gemeinsamen Phasen genau bei dem um eins kleineren Abstand. Die beiden Zeilen mit TX bis 74 benötigen den freien Marker. Der Prüfer testet für jede Phase auch den um zwei Ticks kleineren Abstand. Dieser genügt dort nie. Die Messwerte sind gleichzeitige Zustände im Modell.

## Spätere Änderungen

Die verbleibenden 511 und 460 Paare liegen an denselben zwölf TX-Ursprüngen im alten Timer1. Zu den elf Stellen der Kraftmessung kommt der CALL bei 0x2ca4e hinzu. Vor den untersuchten Zugriffen auf TIFR0, OCR0A und TIMSK0 beim erneuten Start liegen mindestens 30 sichere Auswahlen, bei neuem Timer1 mindestens 34. Die Rechnung benötigt nur sieben. Der Vordergrund behält die Bedingung der [belegten Queue](solo_tx_occupied.md) beim geschützten Wartetest. Für die Kombination Puls vor 0xe7f4 und TX vor 0xe7f6 vergehen nach RETI nur die Kosten eines NOP. Bis zum nächsten Flag bleiben mindestens 2.320 Takte.

## Heizungsuhr

Für die erste Fallgruppe genügt bei TX ein freies TOV3 ohne nachwirkenden Überlauf und TCNT3 höchstens 65.521. Timer3 läuft wie im [regulären Vorlauf](solo_adc_wrap.md) ohne fremde Eingriffe mit Teiler 256. Der frühestmögliche Überlauf liegt dann 14 × 256 + 1 = 3.585 Takte entfernt. Die benötigte [Heizprüfung](solo_tx_heater.md) beginnt innerhalb des Fensters von 2.560 Takten. Die angeschnittene Sperre braucht auch mit der breiten Abschätzung höchstens 874 weitere Takte. Bei 65.522 reicht dieser Vergleich der Obergrenzen nicht mehr. Die Bedingung beschränkt den Beginn dieser Rechnung und verlangt keine laufende Registerabfrage durch die Firmware.

Diese Fälle decken die erste Empfangsfolge unter den angegebenen Bedingungen ab. Keine Aussage über die Häufigkeit, beliebige spätere Empfangsfolgen oder die Erreichbarkeit aller Kombinationen. `releaseProof=False`. Mit den drei Eingaben der [Übernahmeprüfung](solo_tx_dispatch.md) und aktiven Assertions ausführen.

```sh
python3 -B "$R/solo_tx_dispatch_arm.py" "$CURRENT" "$OBSERVER" 2995.zip
```
