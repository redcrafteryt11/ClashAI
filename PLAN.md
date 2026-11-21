# ClashRoyaleKI – Plan

A bot that plays Clash Royale in an emulator by itself. It looks at the screen, decides which card goes where, and taps it onto the field. The deck is Hog 2.6, because a trained model already exists for it.

Testing happens only in Training Camp or friendly battles with a second account. Ladder play gets banned.

## Folders

```
ClashRoyaleKI/
├── references/            the three cloned repos, for reading only, never change them
│   ├── py-clash-bot/      emulator control, menus, starting battles
│   ├── CRBot-public/      card and troop detection
│   └── RoyaleFish/        trained brain (Hog 2.6 model)
├── crki/                  our own code
│   ├── emulator/          ADB connection, screenshot, tap and drag
│   ├── menu/              start battle, "play again", click away rewards
│   ├── vision/            hand cards, elixir, troops on the field, tower HP
│   ├── world/             everything seen as one game state, track enemy card rotation
│   ├── brain/             decides the next move
│   │   ├── rules.py       stage 1: fixed rules
│   │   └── royalefish.py  stage 2: adapter for the RoyaleFish model
│   └── main.py            the main loop: see, think, act
├── data/
│   ├── screenshots/       raw images from real battles
│   └── labels/            labeled troops for training the detection
└── models/                own detection models (YOLO)
```

## Where each piece comes from

**py-clash-bot** provides the controls. Interesting parts are `pyclashbot/emulators/` (connection to BlueStacks, MEmu, ADB), `pyclashbot/bot/nav.py` and `fight.py` (menus, starting and ending battles) and `coords.py` (where things are on screen). Its battle behavior is simple, we replace it completely. The license is non-commercial: private use is fine, selling is not.

**CRBot-public** shows how to detect troops and cards and build a state from them (`env.py`). Its detection runs through Roboflow with an API key. We rebuild it locally with YOLO (Ultralytics), so no account is needed and it is faster.

**RoyaleFish** is the brain. The models in `models/` played a huge number of games in a simulation and learned to defend against real human attacks. The model normally gets its information straight from the simulation, so it is exact: every troop with position and health. We have to give it the same information from screenshots. That is the hardest part of the whole project.

We do not use the RoyaleFish simulation (the "engine"), because it needs a private server APK. Training uses replays instead (stage 7).

## Stages

### Stage 1: Foundation
Connect to the emulator, grab screenshots, tap a spot, drag a card onto the field. A Training Camp battle starts automatically and gets clicked away at the end.
Done when: the bot starts and finishes ten battles in a row without getting stuck.

### Stage 2: Vision (simple)
Detect the four hand cards and the next card. Simple image matching works, because card images always look the same. Also read the elixir bar and the tower HP.
Done when: the terminal output always matches the game.

### Reading the enemy (code exists)
`crki/world/enemy.py` counts the enemy's elixir, remembers the order of their cards and, after eight different cards, knows their whole deck, their hand and which card comes next. Evos are counted per card. `crki/brain/push.py` uses this to decide whether a push is worth it. For this to run live, detection has to report which card the enemy just played (stage 4).

### Stage 3: Rule brain
Fixed rules for Hog 2.6. Examples: if a Hog or Giant comes, Cannon in the middle. With full elixir, Hog at the bridge. Fireball on Witch plus Musketeer. With this the bot already plays real battles against the training AI.
Done when: it beats the training AI regularly.

### Stage 4: Vision (troops)
Detect enemy and own troops on the field, with position. Collect own screenshots, label them with a tool like Label Studio or Roboflow and train a YOLO model. Start with the cards that show up most.
Done when: detected troops are drawn live into the image and are mostly right.

### Stage 5: Connect RoyaleFish
Find out which input format the model expects. This needs the V4 framework from FirstLight CR, which is mentioned in `RoyaleFish/NOTICE`. Then write an adapter that translates our state into that format, and turns the model output (card plus tile) into a tap on screen.
Expect the model to play weaker in the real game than in the simulation, because our detection is never that exact.
Done when: the model plays whole battles and beats the rule brain.

### Stage 6: Keep learning
Record own battles and fine-tune the model on them, so it gets used to the inaccuracy of the detection.

### Stage 7: Training with replays
Keep training the model with real games, without any engine:
- Replay dataset from FirstLight CR (Hugging Face, `VanguardX101/IL_Replay`), only strong Hog 2.6 games
- Record own battles from the emulator (image plus move), so the model learns to play with our detection
- `references/FirstLight_CR/docs/policy_service.md` shows how to send situations to the model and get moves back

We leave out the FirstLight CR and RoyaleFish engines, because they are built from the Null's Royale APK (private server).

## Tools

Python 3.12, OpenCV, Ultralytics (YOLO), PyTorch with CUDA.
Emulator: Google Play Games **Developer Emulator**. Only that one ships with ADB (`localhost:6520`). The normal Google Play Games for players cannot be remote controlled.

## Open questions

- Is the PC's GPU strong enough to run detection and the model smoothly at the same time?
- What exactly does the RoyaleFish model expect as input? (settle in stage 5)
