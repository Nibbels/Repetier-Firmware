# X44 · Welche Rücknahme der Z-Korrektur vor einem Transportstopp möglich ist

**Bei offener Z-Korrektur am inneren X-Schritt entfällt die Ausnahme
der zusätzlichen Timer5-Erneuerungen.** Im unten abgegrenzten V2-Fall
gilt für die gesamte Vorgeschichte bis zum Transportstopp `k = 0`.
Unter den [Uhr- und Sendebedingungen](wait_activeclock.md) reichen
damit 402 ms bis zur vollständigen Folgeprobe, höchstens 10.005
Entnahmen und 804 ms für das Alter des unveränderten Zählers.
Das schließt diese eine Ursache für Phase 4 auch bei frühem Timer1 aus.

Die Warteschleife selbst darf beliebig oft laufen. Entscheidend ist,
ob **danach** beim Stopp über `0x711a` noch verschiedene Ziel- und
Istwerte bei `0x30f86` vorliegen können. Bei Gleichheit gilt die
[gesonderte Zeitrechnung](wait_activesettled.md) unabhängig von der
Zahl früherer Erneuerungen.

## Voraussetzungen und Eingaben

Arduino #2995 ab regulärer Initialisierung, die Speicher-, Register-,
Queue- und Bedienbedingungen des [V2-Profils](wait_activedirect.md)
und Terminal null bis zur betrachteten Abschaltung. Kein Neustart,
keine fremden Schreiber. Für den Fortschrittsnachweis gelten weiter
der gesunde Protokollbeginn, die ununterbrochene Timer5-Frist und
die erzwungenen TX-Entnahmen aus der [Fristenrechnung](wait_activeclock.md).

Zusätzlich darf bis zur fraglichen Stelle **höchstens ein G28** in
der intakten Empfangs-Queue ankommen. Der [Prüfer](wait_activehome.py)
übergibt alle 267 Eingaben des Referenzauftrags dem verknüpften
Empfänger, einmal mit sofortiger Entnahme und einmal mit bis zu
zwei belegten Plätzen. In beiden Fällen liefert die Queue 266 Befehle.
M110 verarbeitet der Parser selbst. Das einzige G28 steht am Anfang.
Die beiden vorbereiteten Folgen belegen die Befehlsauswahl für
diese Eingaben. Dass im tatsächlichen Empfang keine zusätzliche
Referenzfahrt eingeschleust wird, bleibt Voraussetzung.

Der Dispatcher verwendet bei `0x342e0` das G-Bit des aktuellen
Eintrags und vergleicht bei `0x342ee` beide Bytes des G-Felds mit 28.
Der einzige Aufruf von `executeGCode` bei `0x364c2` erhält den
zuvor gelesenen vordersten Eintrag. Direkt nach der Rückkehr wird
er entfernt. Verschachtelte Empfangsbesuche können weitere Einträge
anhängen, aber den vorderen weder ausführen noch entfernen.
Ausgelassene Befehle und ein abgebrochenes Homing sind zulässig.

## Die erste Freigabe

Der Startwert von Freigabe `0x0488`, Ziel `0x046a` und Ist `0x046e`
ist jeweils null. Im Startpfad vor dem äußeren Schleifenkopf fehlt der
einzige positive Freigabeschreiber bei `0x247f8`. Der einzige
Zielschreiber mit möglichem Wert ungleich null bei `0x7900` prüft
die Freigabe innerhalb derselben Interruptsperre nochmals.

Im Timer1 können drei Stellen den Istwert ändern. Der Prüfer folgt
dem Interruptgraphen mit Rückkehrkontext. Die Vergleiche bei
`0x2938c`, `0x2d8ac` und `0x310f0` verhindern bei Gleichheit alle
zwölf Byte-Schreibzugriffe. Die Freigabe eines einzelnen Zweigs öffnet
jeweils genau die vier zugehörigen Schreiber.

Im Profil kann nur `0x347fa` die Kompensation einschalten. Dieser Aufruf
liegt **nach** der Rückkehr der Referenzfahrt bei `0x347f0`. Damit
bleiben Ziel und Ist bei sämtlichen vorherigen `setHomed`-Aufrufen
null. In diesem Zustand kann bei `0x1fed4` kein Warten beginnen.
Mit der ersten Freigabe ist der einzige mögliche G28 verbraucht.

## Eine spätere Abschaltung der Motoren

Nach der Freigabe kann nur noch `disableAllSteppersNow` bei `0x7b70`
die [zusätzlichen Temperaturdienste](wait_activepoll.md) erreichen.

* Beim Warten nach der X- oder Y-Abschaltung ist die Freigabe bereits
  bei `0xd884` gelöscht. Innerhalb des gesamten Motoraufrufs gibt es
  weder den Transportstopp noch einen TX-Poll oder eine neue
  Kompensationsfreigabe. Ein dauerhaftes Warten erreicht den späteren
  Transportstopp überhaupt nicht.
* Nach jeder Rückkehr aus `setHomed` bei `0x7c0a` oder `0x7cd8`
  erreicht der Vordergrund die Z-Abschaltung. Bei Terminal null
  erzwingt `mayDisableMotors` den Zweig von `0x7d84` nach `0x7d88`.
  Die acht geschützten Schreibzugriffe ab `0x7d98` löschen Ziel und
  Ist vollständig, auch bei einer am Anschlag verbliebenen Korrektur.
  Der dritte Aufruf bei `0x7dc0` liegt bereits hinter dieser Löschung.
* Ohne weitere Freigabe bleiben beide Werte null. Jede frühere
  zusätzliche Erneuerung würde also Gleichheit beim späteren
  Transportstopp erzwingen. Das widerspricht der offenen Z-Korrektur.

Drei vorbereitete AVR-Durchläufe prüfen eine ausgeglichene Nullstellung,
einen Restschritt mit sieben Umläufen und einen blockierten Restschritt.
Die Zeit für die Wartefunktion und die letzte Korrektur nach sieben
Umläufen werden vorgegeben. Alle drei Durchläufe enden mit gelöschter
Freigabe und beiden Werten null. Die Umläufe sind keine gemessenen
Erneuerungen des Watchdogs.

## Grenzen und Nachprüfung

Ein zweites G28, ein nicht initialisierter Restwert oder eine
übersprungene Löschung öffnen im Zustandsmodell wieder einen Weg.
Diese Gegenproben zeigen die Abhängigkeit des Beweises. Eine tatsächliche
Druckfahrt mit diesem Ablauf ist damit nicht belegt.
Die ACK-Frist, Empfangsfehler und das blockierende Schreiben benötigen
weiter ihre eigenen Nachweise.

Ab `research/task0032-ports` mit aktiven Assertions, NetworkX 3.4.2,
Quellstand `1b16d032` und Arduino-Archiv #2995. Optional folgt als
drittes Argument das Elternverzeichnis von `Repetier`.

```sh
python3 -B -m unittest joint.wait_activehome_test
python3 -B joint/wait_activehome.py "$SOURCE" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile samt Kennung und LF
`57b54be643e6c231a29e25f0b357dcfd133acdb328944b6a64a561254d1f2634`.
Die [Tests](wait_activehome_test.py) prüfen auch Zwischenziele beider
Vorzeichen, ausgelassene Befehle und vorzeitige Ausstiege. Keine
allgemeine Paarreduktion und keine Hardwarefreigabe.
