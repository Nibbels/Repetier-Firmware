# Solo · Vorlauf der vier lokalen X44-Gruppenversuche

**Der verknüpfte Weg bis zum nächsten X-Anstieg kostet in jedem der vier Bilder mindestens 357 Takte ab Timer1-Rumpf. Bei den Gruppen 2 bis 4 verbleiben nach der vollständigen inneren TCNT1-Lesung mindestens 204 Takte.** Die untersuchten Abzüge von außen 320 und innen 120 ohne E bzw. 200 mit E liegen darunter. Für den inneren Mindestwert muss kein E-Bit vorausgesetzt werden.

Der [Prüfer](solo_group_prefix.py) verwendet die vier Ausgabeverzeichnisse von [solo_group_build.py](solo_group_build.py) mit Variante `prefix` in der Reihenfolge 1, 2, 3, 4. Bei vorbereiteten Verzeichnissen `$g1`, `$g2`, `$g3`, `$g4` und dem zugehörigen AVR-Objdump gilt mit aktiven Assertions folgende Auswertung.

```sh
python3 -B "$R/solo_group_prefix.py" "$OBJDUMP" "$g1" "$g2" "$g3" "$g4"
```

Jede Zeile gehört zu einem eigenen RF2000-X44-Bild. Der Prüfer vergleicht den ELF-Hash mit den Builddaten, bindet den vollständigen Inhalt von `.text` und kontrolliert die disassemblierten Bytes. Der erste Timer1-Rumpfbefehl liegt jeweils bei `0xe5ba`. Gezählt wird bis unmittelbar **vor** das Setzen von X per SBI. Vektoreintritt und eingeschobene Dienste bleiben unbezahlt. Die Spalte innen beginnt nach beiden LDS, sodass auch die vier Lesetakte entfallen.

| Gruppe | Zustände | Ab Rumpf zu X direkt | Ab Rumpf zu X Queue | Erste LDS der inneren Prüfung | Innen zu X Queue |
|---:|---:|---:|---:|---|---:|
| 1 | 22.130 | 357 | 381 | entfällt | entfällt |
| 2 | 22.403 | 357 | 433 | `0x2afbc` | 227 |
| 3 | 22.305 | 357 | 400 | `0x2af1e` | 204 |
| 4 | 22.305 | 357 | 400 | `0x2af1e` | 204 |

Der Graph behält PC und die vollständige Folge der Rücksprungadressen. Alle Datenzweige und beide Möglichkeiten jedes Übersprungs bleiben offen. Die [Kantenkosten](edge_floor.py) berücksichtigen Sprungrichtung und Länge des übersprungenen Befehls. Beide X-Stellen sind erreichbar. Der Kontrolllauf mit Gruppe 1 verwendet denselben äußeren Abzug. Nach einem X-Anstieg ist im gleichen Aufruf kein weiterer möglich. Bei den Gruppen 2 bis 4 gilt eine eigene Kontrolle. Entfernt man nur den erfolgreichen Zweig des vorzeichenlosen TCNT1-Vergleichs, kann nach keiner X-Stelle eine weitere im selben Aufruf erreicht werden. Der Vergleich folgt unmittelbar auf die gesperrte Low- und High-Byte-Lesung. Die Rückkehr aus dem Interrupt beendet den Weg.

Vorausgesetzt sind intakte Rücksprünge und Register, reguläre Eigentümerschaft der Pinzugriffe einschließlich indirekter Speicherzugriffe, gültige Anker, Zählerstände und Vergleichsziele. Dies ist eine Untergrenze der Ausführungszeit. Sie entscheidet weder, ob ein Abzug im gesamten Ablauf zulässig ist, noch belegt sie dienstfähige Interrupts, korrekte Feldübergaben oder eine zulässige Geschwindigkeit.

## Reguläre Budgetprüfung der lokalen Einzelbilder

Zur Reproduktion jeden lokalen Build einzeln mit `--inventory` und seinem Verzeichnispfad anstelle der fünf Argumente aufrufen. Das startet die unveränderte Funktion `inventory` aus `tools/task0034/irq-mask-cfg.py` mit `constant_pwm=True` und `timer1_budget=True`. Das ist eine Auswertung des jeweiligen lokalen X44-Builds. Eine CI-Qualifikation aller Zielbilder steht aus.

- Gruppe 1 besteht diese Prüfung. Die Inventur erfasst 33.416 Timer1-Zustände einschließlich der zusätzlich verfolgten Register- und Interruptinformationen.
- Bei Gruppe 2 legt der Compiler den gesicherten SREG-Wert an `0x2aef2` in `Y+1` ab. Nach einem CALL liest er ihn mit LDD zurück. Die Inventur kennt diesen Wert beim OUT an `0x2aefc` nicht und meldet `unknown SREG restore`.
- Bei Gruppe 3 und 4 findet die reguläre Inventur je 37.713 Timer1-Zustände. Die Budgetprüfung verlangt bei `pending_advance_gate` genau zwei Folgen SEI, dreimal NOP, CLI. Zu `0xe7a0` und `0xe7ee` kommt die neue Öffnung bei `0x2af14` hinzu.

Die kürzesten Wege brauchen keine obere Schranke für die Zahl der Schleifen oder die Länge der Interruptsperren. Für die Budgetprüfung bleiben diese Nachweise erforderlich. `releaseProof=False`.
