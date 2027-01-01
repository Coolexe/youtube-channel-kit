# The loop

Each video should be a little better than the last one, for a reason you can name.

| When | Command | What it does |
|---|---|---|
| Every day | `daily` | Reads public numbers. Writes one page with one job |
| Once a week | `daily` does it | Reads public comments on your videos and on the winners you watch |
| After that | `comments CHANNEL show` | Claude reads them and writes lessons |
| Before each script | `comments CHANNEL lessons` | Strong lessons block the next script until it answers them |
| Before drawing | `mistakes CHANNEL` | What went wrong in earlier pictures |
| 7 days after upload | `numbers`, `kept`, `result` | What stayed, where people left, which rule it proved |

Every command starts with `python3 kit.py`.

## Make it run by itself

**In the Claude desktop app**, open this folder and say:

> Every day at 9, run `python3 kit.py daily` here. Then run `python3 kit.py next`. If the next job is Claude's, do it. If it's mine, tell me in one sentence.

**On a Mac or Linux without Claude**, type `crontab -e` and add this line with your own folder in it:

```
0 9 * * * cd /path/to/youtube-channel-kit && .venv/bin/python kit.py daily >> daily.log 2>&1
```

The computer has to be on at that time.

## How it learns

**A rule** is a guess, such as "the title asks a question". It starts on trial. Three more wins than losses keeps it. Three more losses than wins drops it.

**A lesson** is something viewers say. It's strong when at least 3 of your viewers say it, on at least 2 of your videos. Comments on other channels are only ideas.

**The notebook** is for mistakes in pictures. It counts how many videos had each one.

**Where people left** comes from YouTube Studio, and only you can see it. Open the video, then Analytics, Engagement, Audience retention. Export it as CSV into your channel's `inbox`, then:

```bash
python3 kit.py kept night-trains/01 channels/night-trains/inbox/FILE.csv
```

It names the lines that lost people. After three videos it also knows which **kind** of line keeps losing them.

## Keep it honest

- Change one thing at a time, or you won't know what worked.
- Commenters are a small, loud group. When comments and retention disagree, trust retention.
- One huge video proves little. Look for a pattern in three.
- YouTube sometimes refuses to answer. The kit stops at once and tries again the next day.
