# Solo X44 · Timerzustände der 1.128 verschachtelten TX-Eintritte

**Keines der 511 bzw. 460 Paare tritt in den vier simulierten Druckfahrten mit #2997 und #1433 auf.** 127 TX-Eintritte treffen zwar eine der zwölf Timer1-Adressen. Die zugehörigen Vordergrundadressen fehlen aber schon für sich unter den 1.128 Eintritten. Das gilt für alle 133 bzw. 109 Adressen und damit auch für die 14 der 30 Sonderfälle. Das Ergebnis gilt für den jeweiligen TX-Eintritt, nicht für die gesamte Ausführung des Vordergrunds.

Der [Paarabzug](solo_pair_audit_origins.py) wiederholt die [Rechnung bis zur frühen Rückkehr](solo_tx_return_window.md) auf #2995 und erfasst direkt deren beide Eingangs- und Restmengen. Der [Beobachter](solo_pair_audit_timers.py) erfasst zusätzliche Timerzustände und Schreibvorgänge im AVR-Modell. Der [Abgleich](solo_pair_audit_states.py) verlangt die unveränderten neun [Druckspuren](solo_build_print.md) und vier weitere bytegleiche Spuren. Gemeinsame Abschnitte zählen pro TX-Zeitpunkt nur einmal. Die erste Auswahl von Timer0-COMPA wird wie in [solo_tx_sender.py](solo_tx_sender.py) bis ausschließlich Takt 2.531 nach TX verglichen.

## Wo die erste E-Auswahl früher liegt

Alle Zeitangaben sind CPU-Takte ab TX-Auswahl. In 758 Fällen liegen COMPB und Überlauf von Timer0 beide mindestens 1.532 Takte entfernt. Die letzte Spalte beschränkt sich auf diese gemeinsamen Phasen. Der TX-Marker ist jeweils frei. Die 84er-Zeilen behalten den breiteren Zeitansatz. Die Tabelle prüft die numerischen Bedingungen, die zusätzlichen Pfadannahmen der [Queue-Übernahme](solo_tx_dispatch.md) bleiben bestehen.

| Erste E-Auswahl ab | Bei TX bis | A gesperrt und früher | A aktiv und früher | Abstand erfüllt | Davon gemeinsame Phase |
|---|---:|---:|---:|---:|---:|
| 1.125 aus der Senderprüfung | – | 33 | 27 | 1.068 | 723 |
| 1.359 mit ausgeglichener Korrektur | 74 | 36 | 27 | 1.065 | 721 |
| 1.369 mit ausgeglichener Korrektur | 84 | 36 | 27 | 1.065 | 721 |
| 1.398 mit Timer1-Fenster | 74 | 36 | 27 | 1.065 | 721 |
| 1.408 mit Timer1-Fenster | 84 | 36 | 28 | 1.064 | 721 |
| 1.414 ohne Synchronisierung | 74 | 36 | 28 | 1.064 | 721 |
| 1.424 ohne Synchronisierung | 84 | 36 | 29 | 1.063 | 720 |

**Bei jedem Grenzwert** bleiben unter den früheren Auswahlen drei Fälle nach Sendeende und genau ein mögliches G1-Bytefenster. In allen übrigen früheren Fällen schließt die Fünfergrenze ein neues Byte während TX selbst bei sofortiger Hostreaktion aus. Im G1-Fall bei Takt 143.820.661 ist A bereits aktiv, das Flag und die Auswahl folgen beide nach 75 Takten. Die [Rechnung für die 14 Sendefenster](solo_tx_matched.md) lässt dort COMPA sofort zu und deckt alle Phasen ab. Der zweite aktive G1-Fall hat Flag und Auswahl nach 2.108 und 2.109 Takten. Die zwölf weiteren sehen keine Auswahl vor 2.531. Die fünf G1-Fenster außerhalb der gemeinsamen Phasen bleiben in dieser gesonderten Rechnung enthalten.

## Wie E wieder anläuft

Bei anfangs gesperrtem A liegen 46 Auswahlen vor 2.531. In allen Fällen schaltet Timer1 den Vergleich wieder frei, 34-mal noch der unterbrochene, zwölfmal ein späterer. Keine der 46 TX-Stellen gehört zu den 19 Orten mit höchstens sieben Auswahlmöglichkeiten vor der Freigabe im [laufenden Pfad](solo_tx_rearm.md). Kurze Zeiten bei tatsächlich fehlendem Empfang belegen daher keinen frühen Neustart bei ständig wartendem RX.

Bei den 33 Auswahlen vor Takt 1.125 laufen 32 Freigaben noch im selben Timer1. Die erste Löschung des Flags liegt bei +219 bis +921, das Einschalten bei +246 bis +948 und die tatsächliche Auswahl bei +337 bis +1.062. In 29 Fällen lag beim Löschen schon ein altes Flag vor. Bei 31 Neustarts setzt der Code OCR0A auf den abgelesenen Zähler plus zwei und löscht nochmals. Zweimal bleibt das alte Ziel gültig. So liegt bei TX 129.504.650 die erste Löschung bei +305, das neue Flag bei +310, das Einschalten bei +314 und die Auswahl bei +394. Das kürzeste Beispiel bei TX 131.881.879 behält ebenfalls das Ziel.

Bei 83 aktiven Vergleichen liegt 63-mal ein Puls vor und 20-mal eine gerade erfolgte Neufreigabe. Alle 20 wählen E vor +1.125. Nach einem Puls lassen sich Ziel und nächstes Flag direkt aus dem gezählten Takt und I = 36 herleiten. 53 aktive Vergleiche haben mindestens 22 Timer-Ticks Abstand, davon 52 mindestens 23. Ein früheres Flag erzwingt keine sofortige Auswahl. Bei +1.398 liegen 29 aktive Flags früher, aber nur 27 Auswahlen. Bei +1.424 sind es 30 Flags und 29 Auswahlen.

## Weitere Zeitbedingungen

Die 127 Treffer im Timer1 verteilen sich auf 120 bei 0x2d216, vier bei 0xe7a8, zwei bei 0xe802 und einen bei 0xe7f4. Die zwölf frühen E-Auswahlen darunter liegen alle bei 0x2d216, zehn nach Neufreigabe und zwei mit aktivem Vergleich. In allen zwölf greift die Fünfergrenze.

Für die zwei Eintritte bei 0xe802 prüft der Abgleich den tatsächlichen Ersatz-TOP gegen die Zählerstände, die beiden Schreibstellen und den nächsten Timer1-Vergleich. Bei TX 125.505.730 gilt 1.652 + 1.190 < 4.878, bei TX 140.057.618 gilt 1.306 + 1.190 < 3.434. Beide erfüllen damit auch H = 1.180, nur der erste gehört zur gemeinsamen Phase. Der vorläufige TOP ist in allen 1.128 Fällen 61.000.

TOV3 ist bei allen Eintritten frei, TCNT3 liegt höchstens bei 65.174 und damit unter der [Grenze 65.521](solo_tx_dispatch_arm.md). Die Prüfung rekonstruiert jeden Überlauf und die Löschungen. Ein einzelner Z-Vergleich bei TX ersetzt keine Prüfung an allen sechs Timerenden. Die Untersuchung trifft keine allgemeine Aussage über andere Eingangsfolgen, weitere Phasen oder Hardware. `releaseProof=False`.

## Wiederholung

Mit aktiven Assertions und denselben Eingaben wie in [solo_build_print.md](solo_build_print.md). OLD ist der Stand `1b16d032`, OBSERVER der Stand `0e71ea8a`. Die JSON-Datei und die Ordner müssen neu sein.

```sh
python3 -B "$R/solo_pair_audit_origins.py" "$OLD" "$OBSERVER" 2995.zip origins.json
for program in arduino native
do
    python3 -B "$R/solo_pair_audit_timers.py" "$program" "$BUILD" "$REF" "$ZIP2992" "$BOOT" "$OBJDUMP" 2997.zip 1433.zip "$program"
done
python3 -B "$R/solo_pair_audit_states.py" origins.json arduino native
```

Der Prüfer verlangt für die zusätzlichen Spuren in der Reihenfolge 0, 200, 275 und 500 ms den SHA-256 `6216a17ded7d734e4bfaba1eb1a58211bd39631ee65b06be4dc79af069ee7a3c`. Er verwirft sieben einzeln geänderte Timerfelder auch ohne Verwendung der Prüfsumme.
