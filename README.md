# YouTube Channel Kit

Run a YouTube channel from one folder, on any subject, as Shorts or long videos. It researches, tests your script, checks your pictures, prepares the upload, and learns from your viewers.

It works best with [Claude Code](https://code.claude.com). Claude does the work, and stops whenever a decision is yours.

**It never uploads, posts or spends anything.** You do that part.

## Start in 10 minutes

**1. Get the folder.** Click the green **Code** button above, then **Download ZIP**, and unzip it. Or use git.

**2. Install what it needs.** First get [Python 3.12 or newer](https://www.python.org/downloads/). The one that comes with a Mac is too old to read comments.

Then open a terminal in the folder and paste these one at a time:

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

On Windows, type `python` instead of `python3`, and use `.venv\Scripts\activate` for the second line.

You also need ffmpeg. On a Mac: `brew install ffmpeg`. On Windows: `winget install ffmpeg`.

**3. See what's missing:**

```bash
python3 kit.py setup
```

**4. Open the folder in Claude and say:**

> Start a YouTube channel with me. It's about ___.

No Claude? Every command works by itself. Run `python3 kit.py --help`.

## How it works

One command always knows what comes next, and who does it:

```bash
python3 kit.py next
```

| Step | Who | What the kit does |
|---|---|---|
| Choose the channel's idea | You | Asks three questions |
| Find channels to learn from | Claude | Reads their public numbers every day |
| Design the look | Both | Keeps it in one page, so videos match |
| Write the script | Claude | Runs about 20 checks: hook, questions, facts, length |
| **Read it aloud and make it yours** | You | Won't go on until you have |
| Record the voice | You | Times every word, and lists the ones it couldn't understand |
| Make the pictures | Claude or you | Any tool that gives a video file works |
| Look at every picture | Claude | Scores each line out of 10 and remembers mistakes |
| Upload | You | Gives you captions, cover, title and description |
| Learn | Claude | Counts complaints, finds where people left, updates the rules |

## Try the example first

```bash
python3 kit.py demo
```

```bash
python3 kit.py next small-parts
```

It adds a made-up channel with one finished script. Delete `channels/small-parts` when you're done.

## Run it every day

```bash
python3 kit.py daily
```

It writes one page for each channel: your numbers, videos beating their own channel's normal, what viewers keep saying, and one job for today. To make it run by itself, read [guides/AUTOMATION.md](guides/AUTOMATION.md).

## Guides

- [STORY.md](guides/STORY.md): how to write something people finish
- [LOOK.md](guides/LOOK.md): how to look like nobody else
- [AUTOMATION.md](guides/AUTOMATION.md): the daily and weekly loop
- [MONEY.md](guides/MONEY.md): how channels earn, and what YouTube asks for
- [SOUNDS.md](sounds/SOUNDS.md): 27 free sound effects, and where to get more

## Good to know

- **Nobody can promise views.** The rules here are starting guesses. Your own videos decide which ones stay.
- **Your channels stay on your computer.** Git ignores the `channels` folder. To save them online, make your own private copy and delete that line in `.gitignore`.
- It reads only public pages, signs in nowhere, and never saves a commenter's name.
- It was built and tested on a Mac. Windows and Linux should work, but nobody has tested them yet.

Free to use and change, also for paid work: [MIT licence](LICENSE). Thanks are in [CREDITS.md](CREDITS.md).
