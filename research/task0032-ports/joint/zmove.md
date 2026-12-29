# X44 · E-Dienst vor dem Ändern des Schrittintervalls

Der [Prüfer](zmove.py) schließt zwei weitere Paare des
[gemeinsamen Laufs](continuation.md) auf Arduino #2995. Bei
`0xec24 × 0xa95a` kann COMPA im alten Timer1 gewinnen, bei
`0xec26 × 0xa958` nach dem IN im Vordergrund. Beide Paare waren bei
TX bis 84 und 74 in allen 10.196 gemeinsamen Phasen offen. Das gilt
für das breite Modell und bei fortgesetzter Fahrt, jeweils mit und
ohne Z15 und ohne zusätzliche Mindestfrist für COMPA.

## Was die fünf Aufrufer gemeinsam haben

Am Eintritt in `Extruder::applyCurrentSettings` sind E-Schuld und
Vorhalt null. Eine noch laufende E-Uhr bleibt erlaubt. Der neue
Prüfer kontrolliert im Vordergrundgraphen alle fünf Aufrufstellen
und wiederholt die verknüpften Prüfungen zu [Queue und E-Abbau](fgwait_motors.md)
sowie zum [Laden der Einstellungen](restore_idle.md).

| Aufruf | Warum keine E-Schritte ausstehen |
|---|---|
| `0x1c71a` | Vor dem Bedienbefehl zum Ändern der Werkzeugdaten muss `waitForMotion(AllOutputs, Cancel)` bei `0x1d84c` Erfolg melden. |
| `0x1e0ca` | Beim Umschalten der Mikroschritte gilt derselbe Test bei `0x1dbbe`. |
| `0x12a1c` | M206 für die Extruderkalibrierung läuft nach `idle()` und der Motorabschaltung. |
| `0x1ae02` | `finishMotion()` folgt bei M206 der gleichen Abschaltung. Beim vollständigen Laden gelten die Voraussetzungen für den Start oder das Zurücksetzen. |
| `0x3617c` | Beim Start sind Queue und Direktfahrt ab der BSS-Initialisierung leer. Die vier E-Bytes werden bei `0x35b80…0x35b8c` gelöscht. Timer1 wird bereits vor diesem Aufruf freigegeben. |

Die erfolgreiche letzte Warteiteration lässt weder Queue noch
Direktfahrt noch offene E-Schritte zurück. Frühere Iterationen dürfen
die Bedienoberfläche aufrufen. Auf den Wegen der Motorabschaltung
gelten dieselben Terminalprüfungen wie bei der EEPROM-Freigabe.
Eine Ablehnung wegen Terminalfehler wäre auch beim späteren
Timer1 noch wirksam und würde den untersuchten Warteweg ausschließen.
Der Prüfer verfolgt die verbleibenden Schreibzugriffe bis zum
Intervallvergleich und bis zu den sieben benötigten Öffnungen. Stoppen
einer inaktiven Direktfahrt hat keine Wirkung. Die Invarianten der
[acht Interruptvektoren](fgwait.py) schließen eine neue E-Buchung aus,
auch bei einer Z-Korrektur.

## M206 und die Blocknummer

Für die Zuordnung zwischen Zulassung und Veröffentlichung bindet
`host_edit` vier geprüfte Quelldateien an den Stand von #2995. Die
folgende Zuordnung beruht auf einer Durchsicht dieser Fassung.

* `Session::hostEdit` bildet die Blocknummer aus der ersten Änderung.
  Ein zusätzlicher Widerruf der PID-Kalibrierung muss bei Nutzbyte 16
  desselben Blocks liegen. Auch die zweite Änderung kann daher kein
  weiteres Bit in `patchMask` setzen. Die Änderungen bleiben bis zur
  Veröffentlichung unverändert. `patchAndPublishOwned` ruft den
  Herausgeber ausschließlich für gesetzte Bits auf.
* `0x12a1c` verlangt Block 6. Die beiden Vergleiche vor `0x12a8e`
  lassen 1 bis 6 oder 17 und 18 durch. Keiner dieser Werte erlaubt
  den direkten Übergang bei `0x12600` für die Heizparameter. Der
  zweite Umweg bei `0x12762` verlangt einen Block außerhalb der
  Bewegungsparameter. Es bleibt nur der Übergang bei `0x126cc`.
  Er erfordert den erfolgreichen Leerlauftest und die Abschaltung
  bei `0x126be`.

## Gegenprobe

Die [E-Prüfung](../solo_tx_balance_cut.py) ergibt bei Saldo null
höchstens 164 Takte mit zehn Takten Eintritt, mit dem
[geprüften Eintritt](timer.md) von acht Takten also **162**.
Die Timer1- und Vordergrundzeiten bleiben vollständig erhalten.
Im breiten Fall bei TX bis 84 erreicht die längste erste Lesung
`84 + 983 + 162 + 33 = 1.262` Takte. Bei künstlich 179 Takten für
COMPA bestehen beide Paare noch. Bei 180 erreichen sie die strikte
Grenze von 1.280 und sind wieder in allen Phasen offen.

Es gelten die bisherigen Bedingungen für Initialisierung,
Speicherbesitz, gültige Queue-Zustände, Registererhalt und die
Empfangsfolge bis zur ersten Lücke. `releaseProof=False`.
Die Archivprüfung verwirft elf veränderte Operanden. Die
[Tests](zmove_test.py) vergleichen Präfixsuche und alle 210
Dienstreihenfolgen. Im Verzeichnis `research/task0032-ports` ausführen.

```sh
python3 -B joint/zmove.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.zmove_test
```
