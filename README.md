# ECOSYSTEM: The Survival Experiment

A playable human-vs-AI survival strategy game and interactive machine learning experiment featuring an adaptive predator powered by a NumPy Deep Q-Network (DQN) and a real-time AI Behavior Insights & Analytics engine.

## How to Play (Step-by-Step Gameplay Flow)

1. **Launch & Main Menu**: Run `python main.py`. From the Main Menu, click **ENTER THE WILD** (or press `ENTER`/`SPACE`) to start a match, or open **AI INSIGHTS** (`I`) to inspect historical analytics.
2. **Board & Starting Positions**:
   - The ecosystem is a **20 × 14** grid with perimeter walls, randomly placed **rocks** (solid obstacles), **bushes** (permeable cover), and **7 initial energy fruits**.
   - You (**Ranger**, cyan diamond) start at `(2, 7)` on the west side; the AI (**Stalker**, coral chevron) starts at `(17, 7)` on the east side.
3. **Turn-by-Turn Loop**:
   - **Your Turn**: Move 1 tile (`W/A/S/D` or Arrow Keys) or stay in place (`SPACE`). Moving into a rock or perimeter wall keeps you on your current tile, and the turn counter still advances by `1`.
   - **Fruit Collection**: Stepping onto a gold **Energy Fruit** collects it (`score + 1`) and spawns a new fruit on a free tile.
   - **Predator's Turn**: Unless you already won on your move, the Stalker observes a 24-feature state vector, selects an action (`NORTH`, `EAST`, `SOUTH`, `WEST`, or `WAIT`) via epsilon-greedy DQN policy, and moves 1 tile if unblocked.
   - **Online Learning**: After every predator move, the transition `(state, action, reward, next_state, done)` is added to replay memory (`maxlen=12000`). Once memory holds at least `48` transitions, the DQN runs a minibatch gradient update and decays `epsilon` toward `0.035`.
4. **Win & Loss Conditions**:
   - **You Win (`SURVIVED`)** if:
     - You collect **8 energy fruits** (`score >= 8`), **or**
     - You survive until **turn 90** (`turn >= 90`) without being caught.
   - **The Predator Wins (`CAUGHT`)** if:
     - After its move, the Stalker lands on your tile or an orthogonally adjacent tile (Manhattan distance `|dx| + |dy| <= 1`).
5. **Bushes & Line-of-Sight**:
   - Standing inside a **bush** while not in the predator's direct row/column line-of-sight damps the predator's relative displacement observation (`state[4]` and `state[5]` multiplied by `0.45`), making it harder for the Stalker to pinpoint you. Bushes do **not** prevent capture if the predator gets within 1 tile.

## Requirements
- Python 3.10+ (tested on Python 3.14.10)
- `pygame-ce>=2.5.3`
- `numpy>=1.26`

## Run
```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows:
# .venv\Scripts\activate

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python main.py
```

Optional fixed-resolution launch (window remains non-resizable for Hyprland/tiling WM stability):
```bash
python main.py --size 1280x720
python main.py --size 1366x768
python main.py --size 1600x900
python main.py --size 1920x1080
```

## Controls
- `WASD` or Arrow Keys: Move Ranger
- `SPACE`: Wait / stay still
- `P`: Pause / Resume match
- `R`: Restart current match (preserves learned AI weights)
- `I`: Open / return from AI Behavior Insights Dashboard
- `1` / `2` / `3` (inside Insights): Switch between **Overview & Learning**, **Player & Heatmap**, and **Insights Report** tabs
- `M`: Mute / unmute synthesized sound cues
- `ESC`: Pause during gameplay, close Insights, or exit from Main Menu

## AI Behavior Insights & Analytics
All analytics are computed directly from observed gameplay telemetry and persisted separately from model weights in `data/analytics.db` (SQLite):
- **Player Behavior Tracking**: Directional frequencies, waiting rate and trend, post-fruit exit choices, bush cover turns, close-range direction changes, and a 20 × 14 spatial visit heatmap.
- **Predator Intelligence**: Training update count (`agent.steps`), environment steps, epsilon exploration vs. Q-network greedy decisions, action distribution, pursuit gap closure rate, and per-match reward history.
- **Threshold-Gated Insight Engine**: Generates categorized insights (`MOVEMENT PATTERNS`, `ESCAPE BEHAVIOR`, `PREDATOR INTELLIGENCE`, `LEARNING PROGRESS`, `MATCH PERFORMANCE`) tagged as `Measured` or `Heuristic` with sample-size confidence (`Low` / `Medium` / `High`) and minimum sample thresholds to prevent misleading claims.
- **Visual Charts**: Reward history line chart, survival timeline, predator & player action bar charts, exploration-vs-exploitation donut chart, and 20 × 14 movement heatmap.

## Machine Learning Architecture
- **Algorithm**: Deep Q-Learning (DQN) implemented in pure NumPy (`ecosystem/agent.py`).
- **State**: 24 normalized features (player & predator coordinates, relative displacement, distance, nearest fruit, nearest bush, 3×3 local obstacle occupancy, turn progress, and score progress).
- **Actions**: `NORTH`, `EAST`, `SOUTH`, `WEST`, `WAIT`.
- **Reward Shaping**: Distance change (`(old_distance - new_distance) * 0.24 - 0.035`), `+0.025` for line-of-sight, `+16.0` on capture, `-12.0` on turn-90 survival, `-18.0` on 8-fruit survival.
- **Persistence**: Model weights, target sync steps, and epsilon are saved in `data/predator_brain.npz`; match analytics are stored separately in `data/analytics.db`.

## Project Structure
```text
ecosystem_survival_experiment/
├── main.py
├── requirements.txt
├── README.md
├── .gitignore
├── data/
│   └── predator_brain.npz   # DQN weights (preserved across launches)
├── ecosystem/
│   ├── __init__.py
│   ├── game.py              # World rules, state vector, reward & step telemetry
│   ├── agent.py             # NumPy DQN with replay memory & checkpointing
│   ├── analytics/
│   │   ├── __init__.py
│   │   ├── storage.py       # SQLite schema, safe migrations & aggregate queries
│   │   ├── tracker.py       # Live & historical player/predator behavior tracking
│   │   └── insights.py      # Threshold-gated AI behavior insight generation
│   └── ui/
│       ├── __init__.py
│       ├── app.py           # Fixed-size Pygame-CE loop, audio cues & screen routing
│       ├── theme.py         # Design tokens, font cache & cached shade surfaces
│       ├── layout.py        # Responsive container layout engine (720p–1080p)
│       ├── components.py    # Card, Button, ProgressBar, Badge, Toast, ScrollContainer
│       ├── charts.py        # Line, Bar, Donut, and Heatmap renderers
│       └── screens/
│           ├── menu.py
│           ├── gameplay.py
│           ├── pause.py
│           ├── game_over.py
│           └── insights.py
└── tests/
    ├── test_game.py
    ├── test_analytics.py
    └── test_ui_and_layout.py
```

## Resetting the AI or Analytics
- **Reset AI model**: Close the game and delete `data/predator_brain.npz`.
- **Reset analytics history**: Close the game and delete `data/analytics.db`.

## Running Tests
```bash
PYTHONPATH=.:.venv/lib/python3.14/site-packages pytest -v
```
