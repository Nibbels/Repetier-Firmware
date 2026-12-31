# X44 · Je 640 Sendestarts ab N238 bei 275 und 500 ms

**Die beiden festen Eingänge reichen im AVR-Modell aus, um den
weiteren Verlauf bis N243 bzw. N252 zu berechnen.** Der
[Prüfer](wait_rxforkforward.py) verwendet keine späteren Messwerte
zur Steuerung. Bei den 1.280 Fortsetzungen liest das Programm alle
295.680 geprüften Bytes rechtzeitig. Die Ergebnisse gelten für
Arduino #2995, die feste Vorgeschichte, den Referenzhost mit fünf
offenen Paketen und das Zeitmodell der [Kaltstarts](wait_observe.md).

| Pause | Pakete | Bytes je Start | Größtes Lesealter bei Δ = 0 | Maximum über alle Δ | Wo es auftritt |
|---|---|---:|---:|---:|---|
| 275 ms | N238–N243 | 132 | 572 | 622 | Δ = −258, N243, Byte 11 |
| 500 ms | N238–N252 | 330 | 340 | 766 | Δ = +37, N239, Byte 3 |

Die Tabelle zählt die Bytes je Paket ab eins, das JSON ab null.
Das Alter zählt in CPU-Takten vom Ende des jeweiligen Bytes bis
zur Lesung von UDR0. Bei 766 Takten Alter liegt das nächste
Byte bereits im FIFO. Für beide Fenster
liegt das Maximum unter der Einzelgrenze von 1.279 Takten.
Die Ranggrenzen bei mehreren wartenden Bytes sind eine
[eigene Rechnung](wait_rxforkrank.md).

## Was der Prüfer verändert

Nach dem Kaltstart mit der Testbank aus #2992 und der
Anwendung aus #2995 gelten dieselben [beiden N238-Eingänge](wait_rxforkboot.md)
wie bisher. Der Prüfer übernimmt aus dem laufenden Interpreter auch
die Timer, IRQ-Zustände, Kreditliste und ADC-Phase. Die 8.736 RAM-
und Registerbytes für sich allein reichen dazu nicht aus. Zeitangaben
mit + zählen ab C = 120.474.342.

Die Pause vor N238 wird um jeden ganzen Takt Δ von −320 bis +319
verändert. Das sind 640 mögliche Startlagen bei 640 Takten pro Byte.
Die fünf bereits freigegebenen Pakete N238 bis N242 verschieben sich
gemeinsam. Selbst das früheste Byteende liegt noch 239 bzw. 1.291
Takte nach dem Eingang. Das Startbit darf davor liegen, da der
verwendete Empfänger erst beim Byteende reagiert. Der Prüfer
berechnet alle weiteren Freigaben aus den neu entstandenen
Bestätigungen. Für jedes Paket prüft er die frühestmögliche Sendezeit,
die übergebenen Bytes samt Zeiten und die vollständige Lesefolge.

Bei Δ = 0 werden die Zustände bei +27.636.184 und +31.271.600
mit je einer Prüfsumme über den [Zustandsbericht](wait_rxforkfgboot.md)
einschließlich Speicherhash verglichen. Beides sind Ausgabekontrollen.
Der Prüfer lädt weder diese Abbilder noch die Beobachtungsdateien.
Er setzt den Lauf auch an einer Paketgrenze nicht zurück.

## 275 ms und B33626

Die Zeitangaben in der folgenden Tabelle zählen ab dem jeweils
verschobenen Ende des ersten Bytes. Die festen Timer0-Termine
behalten ihre absolute Lage. Jeder der 22 Timer1-Aufrufe bis
X8108 enthält die zugehörige X-Flanke. Die E-Pulse laufen zweimal
vorwärts und einmal rückwärts. B33626 setzt beide Meldungen.
Bis 90.000 Takte nach dem ersten Byteende wird keine zurückgenommen.
Damit ist die [ruhige Vordergrundzeile](wait_rxforkfg.md) bei
diesen Fortsetzungen mit dem beobachteten Schreibverlauf vereinbar.

| Ereignis | Δ = 0 | Minimum | Maximum |
|---|---:|---:|---:|
| Abschalten nach X8093 | 25.270 | 24.702 | 25.398 |
| RETI X8100 | 50.305 | 49.768 | 50.582 |
| RETI des Haltedienstes | 51.469 | 50.811 | 51.966 |
| Flag X8103 | 59.830 | 59.240 | 60.220 |
| RETI X8106 | 74.284 | 73.444 | 74.702 |
| Flag X8108 | 82.519 | 81.261 | 82.772 |

Die [bisherige alternative Rechnung](wait_rxfork33626.md)
erlaubt die frühe Verarbeitung der Meldungen. Bei Δ = 0 stimmen
ihre Zeitbedingungen. Auf die verschobenen Fenster lassen sich die
Schwellen relativ zum ersten Byteende nur teilweise übertragen.
Bei 29 Startlagen erreicht der Haltedienst 51.840 oder mehr
(darunter Δ = −305 mit 51.966),
bei 148 liegt X8103 vor 59.691, bei 95 liegt X8108 vor 81.900.
Diese Zählungen können sich überschneiden. Eine verletzte
Voraussetzung ist hier kein beobachteter Byteverlust.

## 500 ms und die vier Warteeinträge

Bei Δ = 0 ergibt sich der bisherige [Zustand vor N245](wait_rxfork252.md)
mit drei verbleibenden Warteeinträgen. Der Prüfer ordnet bei jedem
Start die fünf aufeinanderfolgenden Übernahmen im Ring und die
vier Entnahmen den jeweiligen Timer1-Aufrufen zu. Der erste
Warteeintrag gehört zum Flag +31.205.422. Viermal 100.001 Takte
später folgt bei +31.605.426 das Flag für die erste reguläre
Aktivierung. Das letzte Byte von N252 endet zwischen +31.596.592
und +31.597.336. Einschließlich 1.919 Takten Nachlauf bleiben
**6.171 bis 6.915 Takte** bis zu diesem Flag.

Der nächste Vergleich bei +31.652.765 und die erste steigende
X-Flanke bei +31.653.469 sind ebenfalls in allen 640 Fällen gleich.
Davor gibt es keine E-Flanke und bis zum Nachlauf keine neue
Tick-Meldung. Andere Hostabstände, veränderte Timer- oder
Sensorvorgeschichten, ein bereits offener Z-Schritt und das reale
Gerät erfordern gesonderte Prüfungen.

## Wiederholung

Mit denselben sechs Eingaben wie bei [FORKBOOT](wait_rxforkboot.md)
und aktivierten Assertions aus dem Verzeichnis `research/task0032-ports`
ausführen. Ohne `--jobs` läuft die Prüfung seriell, mit mehreren
Prozessen setzt sie `fork` voraus.

```sh
python3 -B -m unittest joint.wait_rxforkforward_test
python3 -B -m joint.wait_rxforkforward --jobs 4 "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995"
```

SHA-256 von WAIT_RXFORKFORWARD einschließlich LF
`6837d6e8ab59b76a4472b4bc816323811bc0a28a365fca2803e9d23088d24741`.
