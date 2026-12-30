# X44 · Empfang über die erfolgreiche Aktivierung von N15

**Byteenden bis C + 942.889 halten die UDR0-Frist ein.** Das sind
462 V2-Bytes bis Ende N35 in den vier Vergleichsfahrten. Die
Aktivierung ist vor dem ersten Byteende von N35 abgeschlossen.
Die auslösende Timer1-Fälligkeit für den ersten X-Schritt liegt
zwischen C + 944.809 und C + 954.646. Die Flanke selbst kommt später.

Der [Prüfer](wait_rxengage.py) übernimmt den [Wecknachweis](wait_rxsettle.md)
auf Arduino #2995 einschließlich der gebundenen Rückkehr nach B26979.
Hinzu kommen die vollständige [Geometrie von N15](wait_rxwakesuccess.md)
und das [ausgeglichene Z-Ziel](wait_rxwakez.md). Der Ring bleibt
belegt, E-Saldo und Vorhalt null, COMPA aus. Die Rechnung verwendet
keine später gemessenen Timer1-Zeiten.

## Welcher Aufruf aktiviert N15?

O7406 ist ab +901.786 fällig. Die Millisekundenprobe kostet in der
Wiederholung und im erfolgreichen Aufruf bis zum ersten Lesezugriff
höchstens 546 eigene Takte. Beide haben bis zur Entscheidung denselben
Pfad. Aus der Grenze für den ganzen Wiederholungsversuch folgt
als untere Grenze des erfolgreichen Flags
901.786 − 896 − 3.420 = **897.470**. Ein Flag vor dem Überlauf
kann also durchaus zur erfolgreichen Auswahl gehören.

Ab +892.000 kosten die möglichen COMPB bis zum ersten X-Termin
höchstens 339 Takte, bei Überlauf gemeinsam 350. Die älteren Dienste
sind am Anfang dieses Fensters bereits abgeschlossen. Die beiden
Empfangsrechnungen überlappen um mehr als die maximale Dauer einer
zusammenhängenden Folge. Bis zur ersten möglichen Abweichung vom
Raster reichen für COMPB 1.030 und für den Überlauf 1.043 Takte
ab Flag. Ab +902.830 ist die 27. Millisekunde sichtbar. Spätestens
4.477 Takte später gab es ein weiteres Flag, sofern nicht schon
vorher eine Aktivierung begonnen hat.

Die vorläufige Umschaltung auf TOP 61.000 erfolgt nach höchstens
896 + 163 Takten. Die [Anzahlrechnung](wait_rxsettle.md) liefert
bei 9.334 Takten ab Auswahl höchstens 18 RX, 18 TX, vier COMPB
und zwei Überläufe. Mit 4.193 eigenen Takten ergeben sich
**9.333 Takte** bis RETI. Selbst mit Auswahl und 128 Takten Zuschlag
bleibt das vor TOP 47.338. Der Zähler wird weder angehoben noch
durch eine Z-Korrektur aufgeteilt. Die erste Schrittanforderung
folgt genau 47.339 Takte nach dem erfolgreichen Flag.

| Ereignis | Frühestens ab C | Spätestens ab C |
|---|---:|---:|
| Flag der erfolgreichen Aktivierung | 897.470 | 907.307 |
| RETI nach der Aktivierung | | 917.536 |
| Flag für den ersten X-Schritt | 944.809 | 954.646 |

## Wechsel der Vordergrundkosten

Bei einer durchgehend offenen Anforderung sind drei Fälle möglich.
Der alte und der neue Aufruf können beide erfolglos sein. Oder
der frische Aufruf ist erfolgreich. In beiden Fällen läuft der
Vordergrund vor der Auswahl mit leerem aktivem Zeiger. Im dritten
Fall ist die Aktivierung schon angeschnitten oder abgeschlossen.
Bis zur unteren Grenze des ersten X-Termins gibt es dann keinen
frischen Timer1 mehr. Dafür gilt ab RETI die [breitere Kurve beim
Zeigerwechsel](wait_rxmotionfg.md) mit 502 Takten bei zwei
Verdrängungen.

Das Maximum der drei Fälle für null bis vier Verdrängungen beträgt
607, 609, 717, 719 und 722 Takte. Mit Unterbrechern ergeben sich
**1.184, 1.268 und 1.353** Takte ab Beginn der Empfangsfolge bis
zur jeweiligen Lesung. Für die letzte Folge sind wiederum 1.919
Takte bis zum Horizont reserviert. N36 beginnt in den aufgezeichneten
Zeiten erst mit dem Byteende +966.023. Sein Empfang benötigt die
Rechnung mit produktiven Schritten und E-Buchungen.

Mit dem Vorlauf von `wait_rxwakesuccess.py replay` als `SLOT` und
den jeweiligen Ergebniszeilen samt LF, mit aktiven Assertions.

```sh
python3 -B -m unittest joint.wait_rxengage_test
python3 -B joint/wait_rxengage.py "$W/observe4" "$SLOT" "$SETTLE" "$WAKEPATH" "$WAKESUCCESS" "$MOTIONFG" "$WAKEZ" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`b30f3aca1e3355bbe9720845223becc23d86efa797d5deec70d127b32dd1305a`.
Keine Freigabe am Gerät oder für den vollständigen Druckauftrag.
