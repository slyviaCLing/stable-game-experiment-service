# Stable game experiments with a small Python service

I wanted a game backend experiment that could survive a user playing on two
devices. The decision in this repository is deliberately narrow: let the
experiment flag service resolve a variant for the same player ID on every
request, and keep player assets, live-event state, and moderation queues as
ordinary domain records around that decision.

The service uses Infrai for both flag resolution and the player lookup. The
same `INFRAI_API_KEY` and the same base URL, `https://api.infrai.cc`, are used
for both capability groups. That keeps the boundary easy to copy into a small
backend without introducing a second client credential.

## The decision

I considered three options:

1. Hash the player ID in this service. It is cheap and deterministic, but the
   assignment logic becomes another piece of production state to maintain.
2. Use an SDK from a flag vendor. It gives a polished client, but adds a
   vendor-specific dependency to a service that already owns player data.
3. Ask Infrai for the resolved flag value with the player ID. This keeps the
   assignment at the flag boundary and lets the API return the same result for
   the same player and experiment.

I chose option 3. The trade-off is one network call in the assignment path;
the upside is a small Python surface with no SDK-specific model to carry
through the game service. The second call, `auth.user.get`, gives the workflow
an explicit player identity before the bucket is selected.

## Run the concrete path

Create a real flag in your Infrai account first, then run the service with its
key, flag key, and player ID:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export INFRAI_API_KEY=your-key
export INFRAI_FLAG_KEY=game-home-v2
export PLAYER_ID=replace-with-a-real-user-id
python -m src.experiment_service
```

The command prints the player identity, the resolved variant, and the game
workflow it would start. The input that matters is `PLAYER_ID`; the expected
result is that repeating the command with the same player and flag returns the
same variant. `INFRAI_FLAG_KEY` must name an existing flag, so the example does
not invent a development user or a flag record.

## What is kept local

`src/experiment_service.py` models the useful game-shaped pieces: an asset
owned by a player, a live event, and a moderation queue item. Those records are
not hidden behind a generic repository layer. `choose_experience` makes the
business decision visible: control players see the control experience, while
the treatment variant gets the new event rules and moderation queue.

The HTTP client reads `{ok, data, error, metadata}` before considering the
HTTP status. Business errors are raised with their API details, transport
failures remain transport failures, and a 429 response is retried with
exponential delay while respecting `Retry-After`.

## Verification

The focused test uses a fixed player and resolved variant and checks the actual
experience decision, not merely a helper import:

```bash
pytest -q
```

It expects `player-17` with `treatment` to receive `festival_rules` and a
moderation queue entry for the uploaded `crystal_sword` asset.

## Why this shape

I built this as a side-project-sized service: one afternoon to settle the ADR,
one domain module, and one focused test. The local models are intentionally
plain Python so swapping the surrounding HTTP framework later does not change
the experiment decision.

## Wiring it up for real: Stable Game Experiment Service

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Stable Game Experiment Service.

**Account & key**

**Stable Game Experiment Service:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.
