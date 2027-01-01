# How to look like nobody else

Viewers call out copies. On one small channel we studied, a third of the comments compared it to a bigger channel with the same look, on every one of its videos.

## Choose these once, then keep them

1. **One place.** Every video happens in the same world: a workbench, one hill, one street.
2. **One thing that never changes colour.** The eye follows it, and people remember it.
3. **One way of drawing or filming.** Cut card, clay, real 3D, old film, pencil.
4. **One voice and one sound.**

## Test it

- Cover the channel name. Would a stranger know it's yours?
- Put a picture next to the three biggest channels on your subject. Does it look like any of them? Change the place, or the way it's drawn.
- Shrink it to phone size. Can you still see the one thing?

## Two looks, one answer

Can't choose? Make three pairs of videos on similar subjects, one in each look. In `episode.json` give both the same `pair`, and name each `look`. After three pairs, `python3 kit.py numbers` tells you which one wins.

Write the answer in your channel's `LOOK.md`.

## Ways to make the pictures

| Tool | Good for | Cost |
|---|---|---|
| [animate](https://github.com/cth9191/animate), a skill for Claude Code | Drawn Shorts, made from code | Free, MIT |
| [Blender](https://www.blender.org) | Real 3D, places and machines | Free |
| A phone and an editor | Real things and real people | What you have |

To add animate, type these into Claude Code:

```
/plugin marketplace add cth9191/animate
/plugin install animate@animate
```

Any tool works, as long as it ends in one video file called `video.mp4` in the episode's folder.

Editing in Premiere? Save each clip in `clips/`, named after its line, such as `hook.mp4`. Then run `python3 kit.py premiere CHANNEL/01` and import `timeline.xml`. Every clip stays separate, so you can move anything.
