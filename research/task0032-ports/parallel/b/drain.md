# M400 mit erneut anstehender Z-Korrektur

**Für einen gehaltenen Gegenschritt genügt die Freigabe bis zur
Richtungswahl.** Ein früherer Widerruf kann die Flanke bis zu einer
weiteren Freigabe verschieben. Ein bereits ausführbarer Saldo bleibt
auch bei erneutem Z-Warten ausführbar. Das grenzt die benötigte
Zusatzbedingung in der [Rechnung ab Freigabe](../../advance/release.md)
und im [M400-Versuch](../../advance/solo_settle.md) ein.

RF2000-X44, Firmware `c48c392c0f0d8cd2fa074e57079126c48d5ed70c`.
Zeitnull ist jeweils der **Eintritt in drain** bei `0x2eeb0` nach
Veröffentlichung von Vorhalt null. Alle Zeiten in CPU-Takten bei
16 MHz. Keine neuen E-Aufträge, kein Besitzerwechsel, keine Störung,
Pause, Direktfahrt oder Rücksetzung. Die Richtung ist das von der
Firmware gesetzte DIR, unabhängig von der tatsächlichen Motorbewegung.

## Was ein Widerruf bewirkt

Ein Aufruf aus dem M400-Zweig bei `0xb346` gelangt zur Entleerung,
wenn die Queue leer ist, keine Direktfahrt oder Pause besteht und
`needsCMPwait()` falsch ergibt. Eine **neue** bewegliche Z-Differenz
kann bei einer späteren Prüfung `cancelDrain()` bei `0xa006`
auslösen. Dabei ändert sich allein die Berechtigung zur Richtungswahl.
Der Vergleich, das Vorzeichen von DIR und der Saldo bleiben stehen.

* Bei Saldo null bleibt höchstens die Abschaltung der E-Uhr. Ein
  erfolgreicher Aufruf darf vor dem letzten leeren COMPA zurückkehren.
* Sind mindestens zwei Schritte offen, darf COMPA bei Bedarf auch
  ohne Entleerung umschalten. Nach jedem Puls bleibt DIR passend.
  Bei schon passender Richtung gilt dies ab einem Schritt. Das Argument
  ist unabhängig vom Vorzeichen und von der Anzahl weiterer Z-Prüfungen.
  Ohne Advance darf COMPA schon für einen einzelnen Schritt umschalten.
* Nur bei Advance, genau einem offenen Schritt und anderer oder
  unbekannter Richtung entscheidet der Zustand beim **ersten COMPA
  ohne gespeicherten Wartewert**. Ist die Freigabe dann erloschen,
  schaltet COMPA die E-Uhr ab. Ist sie vorhanden, wechselt DIR.
  Beim nächsten Vergleich genügt die passende Richtung selbst nach
  Widerruf. Wiederholte Freigaben vor demselben Vergleich verstellen
  diesen nicht. Eine frühere Freigabe, die nur einen Wartedienst
  überdeckt, reicht allein nicht aus.

Damit bleibt die Folge *Freigabe, Widerruf, Abschaltung* im Modell
wiederholbar, ohne einen einzelnen Schritt zu verlieren oder zu
verdoppeln. Für diese Folge lässt sich allein aus der Anzahl der
Freigaben keine Frist ableiten. Ob eine solche Wiederholung zeitlich
in einen Druck passt, ist eine zusätzliche Frage.

## Hinreichende Dienstbedingungen für A und D

Bei durchgehendem [Dienst](../../advance/interval.md) und festem
I = 36 bis 40 gilt bedingt R = 3.963 + 262 + 9 = 4.234. A = 42 × 64 + R
= 6.922 umfasst eine Wartezeit von bis zu 40 Ticks und die Bedienung.
Die folgende Zeitreserve bis DIR reicht auch dann aus, wenn die nächste
Z-Prüfung danach die Freigabe widerruft. Beide Spalten beginnen beim
selben Eintritt. Die rechte Spalte zählt bis zur steigenden E-Flanke.

| Gehaltener Schritt mit unpassender oder unbekannter Richtung | Freigabe bis einschließlich DIR | Bis STEP |
|---|---:|---:|
| Gültiger Altzustand, ggf. gespeicherter Rest | 11.608 | 18.530 |
| Gespeicherter Rest null | 7.246 | 14.168 |
| Außerdem COMPA aus | 4.750 | 11.672 |

Die erste Zeile kostet 323 + 2 × 64 + R + A + 1 bis DIR. Bei
gespeichertem Rest und übernommener Gleichheit dient der erste
Vergleich nur der Wartezeit. Mit Rest null entfällt dieser zusätzliche
Vergleich. Für eine laufende Uhr reichen dann 323 + A + 1. Bei
ausgeschalteter Uhr und Rest null liegt ein übernommenes Ziel höchstens
einen Tick voraus, ein neues zwei. Einschließlich Flag bleiben
323 + 3 × 64 + R + 1. Bis zum Puls folgt jeweils noch A.
Ein früherer E-Puls ohne zwischenzeitlichen Reset garantiert bei diesen
Intervallen an abgeschlossenen Übergaben den gespeicherten Rest null.
Ein aktives Vergleichsziel kann trotzdem noch ausstehen.

Für n bereits ausführbare Schritte oder einen rechtzeitig freigegebenen
Einzelschritt gilt ab Eintritt höchstens 18.530 + (n − 1) × B mit
B = (I + 2) × 64 + R. Bei sieben Rückschritten aus dem bedingten
[stehenden Mischprofil](../../advance/terminal.md) und I = 40 sind
das 60.062 Takte. Für bereits ausführbare Schritte gilt zusätzlich
die frühere Frist ab der letzten Vorhaltfreigabe. Die Zeit bis zum
passenden Aufruf bleibt abhängig von Queue, Z, Vordergrund und
Nachschub. Nach der letzten E-Flanke muss eine spätere zulässige
Prüfung den Saldo null noch feststellen. M400 kann anschließend
das Mesh erneut auswerten und wieder warten.

## Was die verknüpfte Probe abdeckt

[drain.py](drain.py) erwartet als Python-Modul `parallel.b.drain` ab
`research/task0032-ports` die beiden Originalarchive Arduino #3000
und Native #1436 in dieser Reihenfolge. Python ab 3.11 mit aktiven
Assertions. Die [Ladeprüfung](images.py) bindet ZIP, ELF und HEX.
Der Prüfer führt M400 einschließlich der wirklichen Wartefunktion
und COMPA auf demselben Stack aus. Die periodische Funktion sowie
die Berechnung des Z-Ziels sind ausgelassen. Vor den ausgewählten
Prüfungen wird die Z-Differenz vorgegeben. Die Probe belegt die
Zustandsübergänge auf beiden Bildern. Die Zeiten sind Rechnungen
unter den genannten Voraussetzungen. Die IRQ-Latenzen im gemeinsamen
Ablauf, die Herkunft vorbereiteter Zustände aus einem konkreten
Druck und die Mechanik prüft dieser Versuch nicht.

Je Bild schließen **474 Folgen** ab. In 224 davon wird ein gehaltener
Gegenschritt zweimal vor DIR durch eine neue Z-Differenz unterbrochen.
In allen 448 Gegenproben schaltet COMPA ohne Puls ab. Nach der nächsten
Freigabe mit DIR und erneutem Widerruf folgt jeweils genau ein Puls.
250 weitere Folgen beginnen mit ausführbarem Saldo. Beide Vorzeichen,
die Intervalle 36 bis 40 und Beträge 1, 2, 3, 4, 6, 7, 11, 39 und 111
sind vertreten. In jeder Folge führt eine vorgegebene späte Z-Änderung
bei `0xb376` zu einem weiteren Durchlauf der Wartefunktion. Der
E-Saldo bleibt dann null. Je Bild sind 108 Wartedienste, 384
Richtungswahlen, 5.724 Pulse mit 31 Takten Breite und 922 Abschaltungen
abgeglichen. Große Salden und unbekannte DIR sind auch künstliche
Grenzfälle, keine beobachteten Profilmaxima.
