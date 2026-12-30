# RF2000-X44 · Neustart nach gesetztem Watchdog-Reset

**30.12.2026 · Arduino #3000 und Native #1436.** Beide Anwendungen
erreichen in den sechs Simulationen den thermischen Stopp vor der ersten
Entnahme aus dem Empfangsring. Ein separater Test prüft die Wahl der Fehlerursache im Maschinencode
beider Anwendungen.
Die früheren [Prüfer und Ergebnisse für #2997 und #1433](solo_pair_audit_watchdog.md)
bleiben unverändert.

## Reproduktion

Die [Builds und Prüfsummen](https://github.com/Nibbels/Repetier-Firmware/blob/6ae070f514367c531948d0ae09c7aa77f0c7cd68/coordination/tasks/Task0032-auto.md#eingaben-und-abgleich)
gehören zu `c48c392c0f0d8cd2fa074e57079126c48d5ed70c` (BUILD).
[Arduino #2992](https://github.com/Nibbels/Repetier-Firmware/actions/runs/51994454350/artifacts/17931989564)
liefert die Referenz für die Beobachtungspunkte. REF bezeichnet den sauberen
Quellstand `357988099d0d52480b8ea785bb44b8549069eb46` für die
[Testbank](joint_bank.cpp). OBJDUMP ist die ausführbare Datei `avr-objdump` neben `avr-nm` und `avr-objcopy`
aus AVR GCC 7.3.0-atmel3.6.1-arduino7. Verwendet wurden CPython 3.12.16
mit aktiven Assertions, NetworkX 3.4.2, Git und g++ 14.2.0.
Die unveränderten Prüfer stammen von
[`c24ef080`](https://github.com/Nibbels/Repetier-Firmware/tree/c24ef0808c5ae1d790aa3b67b107ee70dd8fe0aa/research/task0032-ports).

Die Argumente der Reset-Prüfung waren die ZIPs #3000 und #1436.
Die Empfangsprüfung lief separat mit BUILD, REF, ZIP #2992, OBJDUMP,
ZIP #3000 und ZIP #1436 in dieser Reihenfolge.
Für den SHA-256 der Reset-Ausgabe wurde am Zeilenanfang der lokale
Dateiname einschließlich der Endung `.zip` durch `ZIP` ersetzt. Für die
parallele Empfangsprüfung wurden nur die sechs Zeilen mit Präfix
`WATCHDOG ` und die drei Zeilen mit Präfix `MATCH ` aufsteigend nach
Bytes sortiert. Alle Zeilen enden mit LF.

| Datei oder Ausgabe | SHA-256 |
|---|---|
| [Reset und Marker](solo_pair_audit_reset_3000.py) | `2589be063e44a84e0f99fed6cca8e9f28bc3004f7b4a59b6284a9ef5fb22d28f` |
| [Neustart und Empfang](solo_pair_audit_watchdog_3000.py) | `43011a29eb588bd496a7c3fdf941b6ecb4109d507fda11e69bdd5b5a0a8741a6` |
| ZIP #2992 | `12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1` |
| STK500v2-HEX aus #1436 | `081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b` |
| Synthetisches Test-EEPROM | `89cf95abae8575a674a2d9cdf9178e9f142b44c60f4a2d86cd9466761a173aa6` |
| Reset-Ausgabe | `fd7c36534f5a9b7356437c46b1fa6124c0338cf3448fc44591309a7321f11d13` |
| Sechs Messungen und drei Vergleiche | `17942652d9c06ce88767ffec1cda621237ae4fff85fe17e1e9a2a4b7787948ee` |

## Ergebnis und Grenzen

* Der [Reset-Prüfer](solo_pair_audit.py) dekodiert beide Anwendungen aus
  dem jeweiligen HEX. Zusammen mit STK500v2 ergeben sich je Bild
  16 Einstiege in den Monitor und 16 WDRF-Wege nach `main`. Dort stimmen
  nach 23.475 Befehlen alle 5.594 statischen Bytes überein.
* Die [lokale Markerentscheidung](solo_pair_audit_marker.py) erfasst je
  Programm 32 Resetmasken und alle 2³² Markerwörter über vier Endklassen
  und 3.328 Übergänge. Sie setzt stabile Eingaben und normale Rückkehr
  der Aufrufe voraus. Die zwei Prüfungen erkennen je Bild 11 Änderungen
  des Startwegs und 11 der Markerentscheidung. Beide neuen Prüfer weisen
  vertauschte ZIPs und #3000 anstelle von #1436 zurück. Die Empfangsprüfung
  verwirft auch #3000 anstelle der Referenz #2992.
* Der [Wiederanlauf](solo_pair_audit_watchdog.py) setzt WDRF und WDE bei
  vorhandenem Heizmarker. Jeder Lauf erzeugt seine eigene X44-Auto-Testbank
  mit synthetischer Hotend-Kalibrierung. Die 127 Bytes kommen im Abstand
  von 640 Takten. Die [drei Zeitreihen](solo_pair_audit_watchdog.md#drei-zeitpunkte-für-dieselben-127-bytes)
  stimmen bis auf den Takt mit den Sollwerten überein.

| Sendebeginn | Bytes bei erster Schleife | Spitze im Ring | Längste Zeit bis UDR-Lesung | Stopp vor erster Entnahme |
|---|---:|---:|---:|---:|
| Ab UART-Freigabe | 127 | 127 | 88 Takte | 40.467 Takte |
| Erstes Byte fertig bei Takt 10.338.000 | 8 | 122 | 356 Takte | 41.599 Takte |
| Ab erster Schleife | 0 | 122 | 340 Takte | 42.019 Takte |

Pro Lauf meldet die Firmware 21-mal `ok 0`. Kein Befehl erreicht
`Commands::executeGCode`. Alle überwachten Heiz- und STEP-Bits bleiben
null. X44 schaltet einmal ein und aus. Die jeweils verglichenen Schleifen-,
Interrupt- und RX-Zeiten, ADC-Veröffentlichungen, X44-Flanken, Ausgaben
und statischen Abschlussbytes stimmen zwischen den Bauwegen überein.

Die sechs Läufe enden jeweils mindestens 19,5 Millionen Takte nach
Beginn der ersten Schleife. Sie decken eine gesetzte Resetursache bei
fester Timerphase und vorgegebenen ADC-Werten ab. Auslösung des
Watchdogs, weitere Hostreaktionen, installierter Bootloader und
elektrische Ausgänge am Gerät bleiben ungeprüft. `releaseProof=False`.
