# T0 und T1 · RF2000-X44 im AVR-Modell

[Arduino #3000 und Native #1436](https://github.com/Nibbels/Repetier-Firmware/blob/6ae070f514367c531948d0ae09c7aa77f0c7cd68/coordination/tasks/Task0032-auto.md#eingaben-und-abgleich)
gehören zu `c48c392c0f0d8cd2fa074e57079126c48d5ed70c`. Der
[Paarvergleich](wait_coldpair.py) prüft beide ZIPs, ELF und HEX.
Die Anwendungen unterscheiden sich in 530 geladenen Bytes. Die vier
Protokolle ab Resetvektor stimmen je Eingabe überein. Verglichen
werden Speicher, Ausgabebytes, Antwortgrenzen und Ausgangsfreigabe.

| Eingabe | Interne Schreibvorgänge | TX-Bytes vor der ersten Anfrage |
|---|---:|---:|
| Keine Boardantwort an 0x51 | 0 | 22, danach Halt |
| Leerer Speicher | 331 | 257 |
| Neustart mit diesen Einstellungen | 0 | 263 |
| Inkompatibles Muster | 342 | 257 |

Bei den drei Starts mit Boardantwort blieb die Freigabe gesperrt.
Der erste Vergleich erfolgt vor der ersten Hosteingabe nach 391
modellierten COMPB-Diensten. Erst dann folgen acht simulierte Anfragen.
Die Kennung meldet RF2000 und einen Extruder. Bett und Hotend melden
23 °C bei Sollwert und Leistung null. Heizen und Fahrt werden
abgewiesen. SHA-256 der Ausgabe mit LF
`6094defd2b15eaf51d986596c200874aa9d23cf05eeec4af3b229db23577d3d6`.

## T0 · Adressen der internen Sicherung

Der [Bootloader-Test](wait_coldbackup.py) lässt den verifizierten
Mega2560-Loader ab 0x3E000 selbst die Leseanforderungen verarbeiten.
Bei jedem EEPROM-Lesestrobe prüft er die vom AVR geschriebenen
Adressregister und vergleicht alle Antwortbytes mit dem synthetischen
Inhalt. Das [frühere Modell](../upload_replay.py) hatte die
Adressverdopplung noch als Eigenschaft der Gegenstelle vorgegeben.

| Simulierte Anfragen | Antworten mit Adress- und Lesevorgängen | Verschiedene Adressen bei 4.096 gelesenen Bytes |
|---|---:|---:|
| Acht-Byte-Blöcke mit Byteadresse wie im alten AVRDUDE-Versuch | 1.024 | 2.048 |
| Fortlaufend ab null in 256-Byte-Blöcken | 17 | 4.096 |
| Rückwärts in 128-Byte-Blöcken mit Wortadresse | 64 | 4.096 |

Beim ersten Verfahren waren beide Hälften gleich. Der Loader
erzeugte für Byte i die Rohadresse `2 * (i & ~7) + (i % 8)`.
Der Test modelliert die 4 KiB mit zwölf wirksamen Adressbits.
Bei den anderen beiden Verfahren erreichte jede Rohadresse von
0 bis 4.095 genau einen Leseimpuls. Es wurden ausschließlich
Lese- und Adressanfragen im Interpreter bei sofortiger serieller
Verfügbarkeit geprüft. Welcher Bootloader am Gerät installiert ist,
wie der Leser am USB-Anschluss arbeitet und ob sich die Sicherung
zurückspielen lässt, bleibt offen.

## T0 · Die externe Sicherung muss vor dem ersten Start vorliegen

Auf #3000 prüft der [erste Start ohne Host](wait_coldmesh.py)
eine eigene externe Belegung mit zehn CRC-geschützten Sektoren
im Format 10 und einer Auswahl für Platz 9. Bei leerem internen
EEPROM entwertete die Firmware **alle zehn Kennungen**, einschließlich
des flachen Profils. Sie schrieb je zwei Nullbytes ab 0x4000 in
Schritten von 0x600 bis 0x7600. Nutzdaten, Auswahl bei 0x7C00 und
alle übrigen Bytes blieben gleich. Erhaltene Nutzdaten allein reichen
nicht aus, um die Profile wieder zu laden.

Nach null bis zehn abgeschlossenen Markerschreibvorgängen wurde mit den
jeweiligen Daten beider Speicher neu gestartet. Alle elf Neustarts
entwerteten genau die noch ausstehenden Kennungen ohne neues internes
Schreiben. Nach jeder Entwertung stimmten beide Speicher mit der
ununterbrochenen Folge überein. Diese Aussage erfasst durch Wiederholung
auch weitere Abbrüche an denselben Grenzen. Sie setzt erfolgreiche
I²C-Transfers und vollständige Schreibvorgänge voraus. Im getrennten
Musterfall des Paarvergleichs blieb die ältere Kennung 9 erhalten.

## T1 · Wiederherstellung und gespeicherter Lüftermodus

Die [Modellprüfung mit dem Mega-Bootloader](wait_coldrepair.py)
versetzt ausschließlich Beobachtungspunkte der bisherigen
[Startprüfung](../startup_serial.py) und [Menüprüfung](../recovery_panel.py).
Beim Ausstieg aus dem Bootloader ohne Eingabe gab es auf #3000
keinen verfrühten Sendeversuch. Ein vorgegebenes altes RX-Byte wurde
verworfen und die frühe Kennungsanfrage beantwortet. Beim separaten
Menütest bestätigte die gehaltene Taste den Dialog erst nach
Loslassen und erneutem Drücken. Die Bettgrenze blieb offen. X44
startete auf Off. Nach Speicherung von Auto blieben die Daten beim
Neustart ohne weitere Schreibvorgänge erhalten. Der Ausgang reagierte
im Modell auf die getrennten Temperatursprünge von Hotend und Bett.

Die sechs Byteprogrammierungen der Bestätigung und die 15 beim
Speichern von Auto erzeugten einschließlich des Anfangszustands
22 interne Speicherbilder. Die Suche begann beim Ausgangszustand
und den 19 Zwischenständen. Nach jeder vollständig abgeschlossenen
Byteprogrammierung bei der Reparatur startete der Prüfer mit dem
entstandenen 4.096-Byte-Bild erneut. Bei gleichen Daten, gleicher Übergabe vom Bootloader, leerem
externen Speicher und gleichen Eingaben genügt ein Lauf pro Bild.

| Durchgang auf #3000 | Verschiedene Startbilder | Davon mit Reparatur | Geschriebene Bytes | Weitere neue Bilder |
|---|---:|---:|---:|---:|
| 1 | 20 | 19 | 156 | 124 |
| 2 | 124 | 119 | 983 | 171 |
| 3 | 171 | 169 | 1.366 | 0 |

Damit sind in diesem Modell auch beliebig viele weitere Abbrüche
an vollständigen Bytegrenzen erfasst. In allen 315 Fällen blieb die Ausgangsfreigabe
gesperrt und X44 ausgeschaltet. Die zwei abgeschlossenen
Menüvorgänge wurden getrennt geprüft. Beide ließen die Bettgrenze
offen. Nur der abgeschlossene Portwechsel stellte Auto wieder her.
Nach dem Beheben eines Fehlers beim Zurücksetzen der Python-Beobachter
bestanden beide vollständigen Wiederholungen.
SHA-256 der Standardausgabe einschließlich LF

- Start und Menü mit `--startup` `3f1c95b50fb67875dc4bf4a4d3f2bbafd8430ec49deb46da3bb42eb96cae94dd`
- Weitere Reparaturabbrüche `a256b63dd5ad6f8320fb807e064f1d6451d6ce2f0c546b73836ec68a3d2342b4`

Die [Hostprüfung](wait_coldbyte.py) verwendet die
[Speicherfunktionen](wait_coldbyte.cpp) aus fünf geprüften Headern
und die vom AVR-Modell nach dem ersten Start erzeugten 4.096 Bytes.
Die Zahl der Zustände und Schreibvorgänge stimmt in allen drei
Durchgängen mit der AVR-Ausführung überein.
Für die 21 Menü- und 2.505 Reparaturschritte prüft sie jeden der
256 möglichen Werte des gerade geschriebenen Bytes und anschließend
eine vollständige Wiederherstellung. Von 646.656 Fällen hatten nur
drei am Ende allein die Bettwarnung. Sie entsprachen dem vollständigen
Bestätigen, dem unveränderten ersten Byte der Portwahl und der
vollständigen Speicherung von Auto. Die Bettgrenze blieb in allen
Fällen unbestätigt. Diese Prüfung betrifft die Speicherlogik. Sie
erlaubt beliebig viele Unterbrechungen nach vollständigen Bytes und
zuletzt ein beschädigtes Byte. Weitere beschädigte Bytes, physische
Spannungseinbrüche oder eine reale Heizfreigabe sind nicht erfasst.

## Wiederholen

Arbeitsverzeichnis ist `research/task0032-ports`, Linux, Python 3.12.16
mit Assertions. Jeder Prüfer läuft in einem eigenen Prozess. Die
Argumente nach dem Skriptnamen stehen in der Reihenfolge des Aufrufs.

| Prüfer | Eingaben |
|---|---|
| `joint/wait_coldpair.py` | Arduino-ZIP #3000 und Native-ZIP #1436 |
| `joint/wait_coldbackup.py` | Arduino-ZIP #3000, Mega2560-Loader-HEX und avr-objdump |
| `joint/wait_coldmesh.py` | Arduino-ZIP #3000 |
| `joint/wait_coldbyte.py` | Arduino-ZIP #3000 und Quellverzeichnis von c48c392c, g++ 14.2 im Suchpfad |
| `joint/wait_coldrepair.py` | Arduino-ZIP #3000, Mega2560-Loader-HEX, avr-objdump. Mit zusätzlichem `--startup` läuft die bisherige Start- und Menüprüfung. Ohne Zusatz folgt die Suche nach Folgezuständen mit drei Prozessen. |
| Python unittest | `joint.wait_coldpair_test` und `joint.wait_coldrepair_test` |

Die Loader- und Werkzeugdateien stammen aus Arduino AVR Boards 1.8.6
und AVR GCC 7.3.0-atmel3.6.1-arduino7. Loader-SHA-256
`081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b`.
Die Startprüfungen verwenden synthetische Uhren, ADC und Peripherie
sowie ausgewählte Interrupts. Watchdog-Ablauf, Timing, reale Platine,
Bootloader, Sensor, Leistungsstufe und Kühlwirkung bleiben ungeprüft.
Keine Verbindung zu einem Gerät, keine Freigabe für einen Versuch.
