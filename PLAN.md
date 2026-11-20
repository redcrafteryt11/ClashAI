# ClashRoyaleKI – Plan

Ein Bot, der Clash Royale im Emulator selbst spielt. Er schaut auf den Bildschirm, entscheidet, welche Karte wohin kommt, und tippt sie aufs Feld. Gespielt wird Hog 2.6, weil es dafür schon ein trainiertes Modell gibt.

Getestet wird nur im Trainingslager oder in Freundschaftskämpfen mit einem Zweitaccount. Auf dem Ladder gibt es Banns.

## Ordner

```
ClashRoyaleKI/
├── vorlagen/              die drei geklonten Repos, nur zum Nachschauen, nie direkt ändern
│   ├── py-clash-bot/      Emulator steuern, Menüs, Kampf starten
│   ├── CRBot-public/      Karten- und Truppenerkennung
│   └── RoyaleFish/        trainiertes Gehirn (Hog 2.6 Modell)
├── crki/                  unser eigener Code
│   ├── emulator/          ADB-Verbindung, Screenshot, Tippen und Ziehen
│   ├── menue/             Kampf starten, "Nochmal spielen", Belohnungen wegklicken
│   ├── sehen/             Handkarten, Elixier, Truppen auf dem Feld, Turm-HP
│   ├── zustand/           alles Gesehene als ein Spielzustand, Gegner-Kartenrotation merken
│   ├── gehirn/            entscheidet den nächsten Zug
│   │   ├── regeln.py      Stufe 1: feste Regeln
│   │   └── royalefish.py  Stufe 2: Adapter für das RoyaleFish-Modell
│   └── main.py            die Hauptschleife: sehen, denken, handeln
├── daten/
│   ├── screenshots/       Rohbilder aus echten Kämpfen
│   └── labels/            markierte Truppen fürs Training der Erkennung
└── modelle/               eigene Erkennungsmodelle (YOLO)
```

## Woher welches Stück kommt

**py-clash-bot** liefert das Bedienen. Interessant sind `pyclashbot/emulators/` (Verbindung zu BlueStacks, MEmu, ADB), `pyclashbot/bot/nav.py` und `fight.py` (Menüs, Kampf starten, Kampf beenden) und `coords.py` (wo was auf dem Bildschirm liegt). Das Kampfverhalten selbst ist dort simpel, das ersetzen wir komplett. Lizenz ist nicht-kommerziell: privat okay, verkaufen nicht.

**CRBot-public** zeigt, wie man Truppen und Karten erkennt und daraus einen Zustand baut (`env.py`). Die Erkennung läuft dort über Roboflow mit API-Key. Wir bauen das lokal mit YOLO (Ultralytics) nach, dann braucht man keinen Account und es ist schneller.

**RoyaleFish** ist das Gehirn. Die Modelle in `models/` haben in einer Simulation sehr viele Spiele gespielt und gegen echte menschliche Angriffe verteidigen gelernt. Das Modell bekommt seine Infos normalerweise direkt aus der Simulation, also ganz genau: jede Truppe mit Position und Leben. Wir müssen ihm dieselben Infos aus Screenshots liefern. Das ist die schwerste Stelle im ganzen Projekt.

Die Simulation von RoyaleFish (die "Engine") nutzen wir nicht, weil sie eine Privatserver-APK braucht. Trainiert wird stattdessen mit Replays (Stufe 7).

## Stufen

### Stufe 1: Fundament
Emulator verbinden, Screenshots holen, an eine Stelle tippen, eine Karte aufs Feld ziehen. Ein Kampf im Trainingslager wird automatisch gestartet und am Ende weggeklickt.
Fertig, wenn: der Bot zehn Kämpfe hintereinander startet und beendet, ohne hängen zu bleiben.

### Stufe 2: Sehen (einfach)
Die vier Handkarten und die nächste Karte erkennen. Das geht mit einfachem Bildvergleich, weil die Kartenbilder immer gleich aussehen. Dazu den Elixierbalken auslesen und die Turm-HP.
Fertig, wenn: die Anzeige im Terminal immer mit dem Spiel übereinstimmt.

### Gegner lesen (Code steht schon)
`crki/zustand/gegner.py` zählt das Elixier vom Gegner mit, merkt sich seine Kartenreihenfolge und weiß nach acht verschiedenen Karten sein ganzes Deck, seine Hand und welche Karte als Nächstes kommt. Evos werden pro Karte mitgezählt. `crki/gehirn/push.py` entscheidet daraus, ob sich ein Push lohnt. Damit das live läuft, muss die Erkennung melden, welche Karte der Gegner gerade gespielt hat (Stufe 4).

### Stufe 3: Regel-Gehirn
Feste Regeln für Hog 2.6. Beispiele: Kommt ein Hog oder Riese, Kanone in die Mitte. Bei vollem Elixier Hog an die Brücke. Feuerball auf Hexe plus Musketier. Damit spielt der Bot schon echte Kämpfe gegen die Trainings-KI.
Fertig, wenn: er die Trainings-KI regelmäßig schlägt.

### Stufe 4: Sehen (Truppen)
Gegnerische und eigene Truppen auf dem Feld erkennen, mit Position. Dafür eigene Screenshots sammeln, mit einem Tool wie Label Studio oder Roboflow markieren und ein YOLO-Modell trainieren. Erst nur die Karten, die oft vorkommen.
Fertig, wenn: die erkannten Truppen live im Bild eingezeichnet werden und meistens stimmen.

### Stufe 5: RoyaleFish anbinden
Herausfinden, welches Format das Modell als Eingabe erwartet. Dafür braucht man das V4-Framework von FirstLight CR, das in `RoyaleFish/NOTICE` steht. Dann einen Adapter schreiben, der unseren Zustand in dieses Format übersetzt, und die Ausgabe des Modells (Karte plus Feld) in einen Tipp auf dem Bildschirm.
Rechnen muss man damit, dass das Modell im echten Spiel schwächer spielt als in der Simulation, weil unsere Erkennung nie so genau ist.
Fertig, wenn: das Modell ganze Kämpfe spielt und besser ist als das Regel-Gehirn.

### Stufe 6: Selbst weiterlernen
Eigene Kämpfe aufnehmen und das Modell damit nachtrainieren, damit es sich an die Ungenauigkeit der Erkennung gewöhnt.

### Stufe 7: Training mit Replays
Das Modell mit echten Spielen weitertrainieren, ganz ohne Engine:
- Replay-Datensatz von FirstLight CR (Hugging Face, `VanguardX101/IL_Replay`), daraus nur starke Hog-2.6-Spiele nehmen
- Eigene Kämpfe aus dem Emulator aufnehmen (Bild plus Zug), damit das Modell lernt, mit unserer Erkennung zu spielen
- `vorlagen/FirstLight_CR/docs/policy_service.md` zeigt, wie man dem Modell Situationen schickt und Züge zurückbekommt

Die Engine von FirstLight CR und RoyaleFish lassen wir weg, weil sie aus der Null's-Royale-APK (Privatserver) gebaut wird.

## Werkzeuge

Python 3.12, OpenCV, Ultralytics (YOLO), PyTorch mit CUDA.
Emulator: Google Play Games **Developer Emulator**. Nur der hat ADB dabei (`localhost:6520`). Das normale Google Play Games für Spieler lässt sich nicht fernsteuern.

## Offene Fragen

- Reicht die Grafikkarte im PC, um Erkennung und Modell gleichzeitig flüssig laufen zu lassen?
- Was genau erwartet das RoyaleFish-Modell als Eingabe? (in Stufe 5 klären)
