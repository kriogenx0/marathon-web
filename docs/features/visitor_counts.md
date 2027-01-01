# Visitor counts

Shows which posts about the game brought people in, and how many of them started a game.

## How it works

The page loads [Umami](https://umami.is), Alex's own analytics server at
`https://analytics.homecloud.one`, from a script tag in `web/shell.html`. It counts only on
`marathon.dancepartygames.com` and sets no cookies. If it is down or blocked, the game runs as usual.

- **Visits:** each page view, with its address. A post links to the game with
  `?choose&utm_source=<place>&utm_medium=post&utm_campaign=remaster`, and `web/games.js` keeps those
  words when a game is chosen.
- **Starts:** pressing Play, Continue or start over sends a `play` event (`web/analytics.js`) with
  the game and the `source`: the link's `utm_source`, `dancepartygames` in the hub's frame, or `none`.
- **Not sent:** the `dpg` parts of the address, which say who is playing on Dance Party Games.

| Place | `utm_source` |
| --- | --- |
| Marathon's Story Forum | `storyforum` |
| Classic Marathon Discord | `discord` |
| The Pfhorums | `pfhorums` |
| Steam discussions | `steam` |
| Reddit | `reddit` |

## Where to read it

Sign in at `https://analytics.homecloud.one`, open the Marathon website and look at the UTM report
for visits by place, and at the `play` event's `source` property for starts.

## Tests

`web/test/games.mjs` checks, with a stand-in for Umami, that a start is counted for the post and
that the player isn't sent.

## Known limits

- A later visit from a bookmark or a typed address counts as `none`.
- People who block analytics aren't counted.

## History

- Implemented 2027-01-01, released in v1.3.2.
