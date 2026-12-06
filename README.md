# London Room & Flatshare Tracker

Automated tracker for finding a spacious double room in a shared flat in London, tailored to:
- **Budget:** `≤ £1,000/month` inclusive of bills (automatically adjusts listings that exclude bills)
- **Commute:** `≤ 40 mins` to **Goldman Sachs International UK (Plumtree Court, EC4A 4AU)** via TfL API + corridor fallbacks
- **Flatshare:** `≤ 3` flatmates (requires `≥ 2` bathrooms or en-suite if `> 2` flatmates)
- **Space:** Boosts listings mentioning spacious double rooms, desk/WFH space, TV room, or en-suite
- **Safety & Tiffin:** Scores area safety via `data.police.uk` and proximity to London Indian tiffin hubs
- **Car Decision:** Flags listings with driveway/permit parking vs. recommending selling the car
- **Alerts & Exports:** Sends instant **Telegram** alerts and exports ranked matches to `data/listings.csv` and `data/listings.json`

## Setup

```bash
cd /Users/aravinds257/Work/london-room-tracker
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` and add your `TELEGRAM_BOT_TOKEN` (from `@BotFather`) and `TELEGRAM_CHAT_ID` (from `@userinfobot`).

## Usage

Test the pipeline locally with sample listings:
```bash
python3 run_tracker.py --demo --dry-run
```

Run a live scan (no Telegram alerts):
```bash
python3 run_tracker.py --dry-run
```

Run a live scan with Telegram alerts:
```bash
python3 run_tracker.py
```

## Scheduling (every 30 minutes via cron)
```cron
*/30 * * * * cd /Users/aravinds257/Work/london-room-tracker && .venv/bin/python run_tracker.py >> data/tracker.log 2>&1
```
