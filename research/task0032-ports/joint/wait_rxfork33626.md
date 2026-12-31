# X44 · Die erste Folge bei 275 ms mit Temperaturdienst

Der [Prüfer](wait_rxfork33626.py) kommt ohne den späteren
Tick-Zustand bei +27.636.184 aus. Unter den zusätzlichen
Zeitbedingungen unten ergeben sich für N238 bis N243 höchstens
**1.279, 1.779 und 1.863 Takte** bis zu den drei Lesungen.
Bei der ersten Lesung ist die Grenze ausgeschöpft. Die
132 Byteenden laufen ohne Neustart über alle Paketgrenzen.
In der Aufzeichnung beträgt das größte Einzelalter 572 Takte.

## Vordergrund und Timer0

Der letzte [Schleifenkopf](wait_rxforkfg.md) bei +27.544.678
und der [Eingang](wait_rxforkcut.md) bei +27.547.078 haben
leere Tick-Wörter. Alle Abstände ab hier zählen vom ersten
Byteende bei C + 27.547.637 auf Arduino #2995. B33626 kann
bei 51.941 beide Meldungen setzen. Nur wenn die letzte zulässige
Auswahl strikt davor liegt, gilt die enge Vordergrundkurve.
Die [breite Kurve bei Bettanforderung null](wait_rxcruisefg.md)
deckt alle übrigen Fälle einschließlich einer bereits laufenden
Wartezeit ab. Sie lässt die Temperaturverwaltung und die dritte
Druckprobe zu.

Die uneingeschränkte Rechnung mit altem und frischem Timer1
liefert 753, 755, 757, 932, 989 und 991 eigene Takte.
Sie gilt für die Timer0-Rechnung der ganzen Folge. COMPA benötigt
höchstens 1.248 Takte bis zur Auswahl, COMPB und Überlauf
höchstens 1.566 und 1.652 bis zur Rückkehr. Damit gelten die
[Voraussetzungen für die Timerabstände](wait_rxforkmovetime.md)
auch mit der breiten Kurve. Bis zum ersten ausgeschlossenen
Timer1 bleiben 1.010 Takte.

## Vier Bedingungen an die Zeitlage

Die [bisherigen Grenzen](wait_rxforkedge.md) für die Abschaltung
nach X8093 und das Flag für X8103 bleiben bestehen. Die
Haltegrenze wird enger. Alle vier Bedingungen werden an den
Interruptzeiten geprüft und bleiben für andere Abläufe offen.

| Ereignis | Benötigt | Aufgezeichnet |
|---|---:|---:|
| Rückkehr von X8100 | 49.000–51.200 | 50.305 |
| Rückkehr des Haltedienstes nach X8100 | vor 51.840 | 51.469 |
| Rückkehr von X8106 | spätestens 75.520 | 74.284 |
| Flag für X8108 | 81.900–82.900 | 82.519 |

In drei geschlossenen Intervallen kann höchstens ein Timer1
wirksam sein. Der Prüfer nutzt diese Einschränkung nur, wenn
das gesamte Intervall vom Byteende bis zur letzten zulässigen
Auswahl darin liegt.

- **51.200–52.470** enthält höchstens X8101. Sein Flag folgt
  frühestens bei der Rückkehr von X8100. Bis X8102 vergehen
  mindestens weitere 3.471 Takte.
- **75.520–81.899** enthält höchstens X8107. X8106 ist beendet,
  das nächste Flag nach X8107 noch ausgeschlossen.
- **83.772–85.589** enthält höchstens X8108. Mit 872 Takten
  Anlauf ist X8108 spätestens bei 83.772 ausgewählt. Bis X8109
  vergehen ab dem Flag mindestens 3.690 Takte.

Für 13 Kombinationen aus Wartebeginn, Rang und COMPA-Klasse
reicht erst die Kurve für einen Timer1 mit 583, 585, 587, 717,
774 und 776 Takten. Bei den Byteindizes 118 bis 120 ab null
kostet der Fall ohne COMPA bis zu 84 für TX, 495 für B33632,
80 für O9037, 587 für die Öffnungen und 33 für das Lesen.
Die Summe ist 1.279. Der [Grenztest](wait_rxfork33626_test.py)
verwirft schon einen zusätzlichen Takt.

Es gelten das normale G1-Profil mit belegtem Ring, die
Heizbedingungen, das unveränderte Bewegungsprofil und die
Dienstgrenzen der früheren Prüfungen. Die zusätzlichen
Zeitbedingungen folgen bisher aus der Aufzeichnung.
Die Lücken zwischen den Folgen und die Hardwareabnahme
bleiben offen.

## Reproduktion

Das Modul `joint.wait_rxfork33626` erwartet zuerst die Verzeichnisse
`observe4` und `snapfg30c`, danach die Berichte FORKMOVE, FORKCUT,
FORKGRID, FORKFGQUIET, BRAKETX, LASTFG und FORKX in dieser Reihenfolge.
Für die Vordergrundprüfung genügen der Eintrag 27544678 in
`275.json` und das zugehörige Abbild `275-27544678`. Eine zweite
Ausführung mit genau diesem Ausschnitt ergab dieselbe Ausgabe.
SHA-256 von WAIT_RXFORK33626 einschließlich LF ist
`4305bab94308b3e38edbb615e6d2448291b59e5408871d26f1f092821959d2e4`.
