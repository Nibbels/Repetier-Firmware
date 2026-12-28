# Solo X44 · Welcher TX darf mit 74 Takten angesetzt werden?

**Ohne gesetztes Bit 7 von `UsbSerial::lossFlags_` genügen für TX 74 statt 84 Takte.** Das gilt ab der Initialisierung bei 0x2a100 bis zum ersten Setzen bei 0x1069e. Danach gilt es wieder ab dem Ende desjenigen TX, der die markierte Position erreicht, bis zum nächsten Setzen. Der TX, der das Bit löscht, braucht selbst noch die obere Grenze von 84 Takten.

[solo_tx_marker.py](solo_tx_marker.py) überprüft das verknüpfte RF2000-X44 aus #2995 mit den beiden Eingaben von [solo_tx_phase.py](solo_tx_phase.md). Er wiederholt die [Vektorprüfung](solo_tx_prices.md) und ordnet die direkten Schreibzugriffe zu. Es gelten die bisherigen Bedingungen für die Objekte, den Stapel, das Nullregister, die exklusiven Besitzer der Ringzeiger und die unterbrechungsfreien Vektoren.

| Schreibstelle für 0x0629 | Wirkung auf Bit 7 |
|---|---|
| 0x2a100 | Initialisierung mit null |
| 0x1069e | Der Vordergrund setzt 0x80 beim Vorbereiten der Resend-Antwort |
| 0x29f90 | Beide RX-Wege erhalten Bit 7 |
| 0x29f5e | TX löscht Bit 7 nach der Ausgabe des markierten Bytes |

Der RX-Vektor übernimmt die Statusbits mit Maske 0x1c oder setzt das unterste Bit. Die Prüfung umfasst alle 65.536 Kombinationen aus altem Zustand und Statusbyte sowie alle 256 Werte für den zweiten Weg. Ein fehlerfreies RX-Intervall für sich allein garantiert kein freies Bit 7.

## Wann erreicht der Sender die Markierung?

Der Vordergrund prüft, dass der Präfix der Resend-Antwort positiv ist, in der Antwort liegt und die gesamte Antwort in den freien Teil des Rings passt. Der Präfix umfasst die Länge der Antwort abzüglich vier Bytes. Der verfügbare Platz ist (Lesezeiger − Schreibzeiger − 1) modulo 64. Bis zur Veröffentlichung darf nur der Sender den Lesezeiger bewegen. Unterbrechungen können daher die verbleibende ältere Ausgabe nur verkürzen.

Für alle **113.280** zulässigen Kombinationen aus den beiden Ringzeigern und den Längen der Prüfung erreicht der Sender die markierte Position genau einmal. Das geschieht nach den früheren Bytes und dem Präfix der neuen Antwort. Vier weitere Antwortbytes folgen. Während der früheren Ausgabe ist keine versehentliche Gleichheit durch einen Ringumlauf möglich. Voraussetzung für das Erreichen bleibt, dass die Antwort tatsächlich veröffentlicht und übertragen wird.

Der TX-Vektor vergleicht den fortgeschalteten Lesezeiger nach dem UDR-Schreiben mit der gespeicherten Position. Bei Gleichheit löscht er nur Bit 7. Die Aussage betrifft die Übergabe an UDR. Sie besagt weder, dass die gesamte Antwort auf der Leitung angekommen ist, noch dass der Parser ein weiteres Kommando zulässt. Für einen unbekannten Zustand oder ein offenes Resend-Fenster bleiben die 84 Takte maßgeblich. `releaseProof=False`.
