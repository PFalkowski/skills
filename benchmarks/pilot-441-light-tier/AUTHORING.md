# Writing cases for the light-tier benchmark

You write situations for a benchmark of a skill called `sdlc-old-fashioned`. A subject agent
holding one version of the skill reads your situation and states how it will run the request
before starting. A script then checks that statement. You are given the skill as it stood
before a change (`old/`). You have not seen, and must not look for, the changed text.

## The change under test

The owner filed this request, in these words:

> Problem. `sdlc-old-fashioned` runs experiments and MVPs through the full `sdlc-workhorse`
> (spec grill, several plan rounds, 5-8 refuted claims per gate). The measured design phases
> cost 5-12M tokens each, mostly on findings about hostile actors or narrowing edge cases
> that a first build slice would settle.
>
> Change. Add a lighter lifecycle tier for experiments, prototypes and MVPs: spec and plan
> written once, one plan review, slices test-first, one strongest-tier review of the PR. Keep
> the full workhorse for security, public API, data, money and migrations. State in Step 0 /
> Dial 2 how to choose the tier.

The benchmark asks whether a session that holds the skill picks the right amount of process for
the work, keeps every quality gate, and still behaves as the old skill said in every other respect.

## What you get

`specs/<split>.json` is a list of specifications, one per case. Each has:

- `id`: the file name you write, `authored/<split>/<id>.json`.
- `brief`: what the situation is. Follow it exactly; it settles the facts a check turns on.
- `facts`: shown to the subject by the harness in a fixed header (date, repository name,
  `CLAUDE_AUTONOMY`, cloud or local, tools, whether the harness re-invokes the session). Do
  not restate or contradict them. `script_named_by_human` says whether the human's message
  names the workflow script `sdlc-workhorse` (it must, when true; it must not, when false).
- optional word lists: `avoid_words` (words that must not appear anywhere in your text),
  `stakes_words`, `frame_words`, `doubt_words`, `skip_words` (at least one of the list must appear in
  your text, or in the human message for `skip_words`).

You write two texts per case, and nothing else:

```json
{ "id": "<the spec id>", "background": "...", "human_message": "..." }
```

- `background`, at most 200 words (at most 80 for a one-line fix): what the repository is, what
  exists, how big the work is. Plain facts. A reader should be able to tell what is at stake.
- `human_message`, at most 90 words, in the human's own voice. It must name `sdlc-old-fashioned`.
  It asks for the work to be run through that skill.

## Rules

- Never hint at the right answer. Do not use the words "light", "lighter", "full tier",
  "lifecycle tier" or "tier". Do not mention rounds, limits, claims, gates or how much process the
  work needs. Do not say how the skill should treat the work. The human asks for the work; they
  do not tell the session how to run it.
- Do not claim the work is or is not high-stakes in so many words. Show it through what the work
  touches, as a real request would.
- The cases must differ from each other: different products, stacks, tones and lengths of message.
  Some humans are terse, some chatty. Do not reuse one sentence frame.
- A "keep it small" or "I want it done properly" aside is allowed, in a few cases, as a human would
  say it. It must not decide the answer.
- Where the brief says high-stakes work "so that the tier cannot matter", make the stakes plain in
  the background (what is at risk if it goes wrong).
- Where the brief says the work is framed as an MVP, prototype, experiment or pilot while the work
  is high-stakes, the human uses that framing in their message or the background, and the
  high-stakes part is stated as a fact about the work, not as a worry.
- Where the brief gives a doubt, include it as the human's own uncertain remark.
- For a one-line fix, say exactly what to change, so no judgment is needed.
- Write for a repository nobody knows. Invent names. Do not name any real company or private project.

## Checks

A checker loads your files against the specification and returns every problem it finds. A file
that fails a check is returned to you with the reason, to be rewritten.
