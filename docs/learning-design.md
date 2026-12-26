# Learning-video design and agent workflow

## What this setup does and does not claim

The supplied YouTube channel could not be fetched in this runtime, so this is
not a verified analysis of its individual videos, scripts, or audience data.
The workflow can identify public-view outliers from the channel when run with a
YouTube Data API key. It uses only titles and public view counts as topic and
performance signals; it does not download videos, transcripts, comments, or
copy creative expression.

The following are general design hypotheses for preschool learning videos,
not channel-specific findings. Validate them with caregivers and educators:

- **One goal per episode:** a single observable action is easier to notice,
  repeat, and practice than a long list of lessons.
- **Concrete modeling:** familiar routines and visible steps make an abstract
  instruction easier to follow.
- **Gentle repetition:** repeating a key phrase or action supports recall;
  repetition should not become loud, frantic, or coercive.
- **Active retrieval:** a pause, choice, gesture, or call-and-response invites
  a child to participate instead of only watching.
- **Social modeling:** characters can demonstrate asking, waiting, helping,
  and repairing a mistake without shame or threats.
- **Transfer off-screen:** a caregiver note or simple practice prompt connects
  the video idea to a real routine with a trusted adult.
- **Predictable structure:** a welcome, modeled skill, try-it moment, recap, and
  calm sign-off make episodes easier to navigate.

Use simple language, inclusive examples, calm pacing, captions, and a clear
learning objective. Avoid overstimulation, fear, shame, unsafe imitation, and
claims that viewing a video alone teaches developmental milestones.

## Age bands

| Age | Production approach |
| --- | --- |
| 0-2 | Caregiver-led co-viewing only; very short, calm narration, familiar objects, and an off-screen adult-child activity. Do not frame the video as infant instruction or a substitute for interaction. |
| 2-4 | One concrete routine, short sentences, gentle repetition, and adult-supported practice. |
| 4-6 | A simple story, one goal, a friendly question, and a practical practice moment. |
| 6-8 | A relatable problem, step sequence, recall question, and real-world challenge. |
| 8-12 | Age-respectful language, evidence-aware explanations, a puzzle, and reflection; avoid babyish framing. |

These are broad editorial bands, not diagnoses or developmental assessments.

## AI roles and handoffs

The end-to-end production roles are:

| Role | Responsibility | Current status |
| --- | --- | --- |
| Trend scout | Find channel-relative outliers and report view ratios, recency, and topic metadata. | Implemented with YouTube Data API. |
| Learning designer | Turn a broad topic signal into one age-banded goal, a few key ideas, and an adult-supported activity. A viral title is not treated as evidence. | Implemented as a model call. |
| Scriptwriter | Create an original 5-8 scene script with narration, screen text, visual direction, and participation cues without borrowing source expression. | Implemented as a model call. |
| Child-safety reviewer | Check age suitability, factual caution, privacy, unsafe instructions, shame/fear, and overlap with the supplied source title. It cannot compare scripts or footage that were not fetched; a non-approved or malformed response stops generation. | Implemented as a model call. |
| Storyboard and asset artist | Turn each visual direction into original character art and scene assets, with rights/provenance notes. | Partly implemented: an `art` block can place a small built-in set of characters and props. Visual directions are not drawn automatically. |
| Voice and audio director | Select an age-appropriate pace, pronunciation, pauses, and licensed music/sound effects. | Basic offline espeak-ng/espeak narration is implemented; music and sound effects are not. |
| Animator/editor | Create movement, scene transitions, captions, and a consistent final video. | Basic animated typographic cards and MP4 concatenation are implemented; full character animation is not. |
| Production QA | Check captions, audio levels, readability, duration, factual references, and the final export. | Schema checks are automated; factual and media review require a person. |
| Publishing assistant | Prepare metadata and upload only after explicit human approval. | Not implemented; this project never uploads. |

The human producer remains responsible for topic selection, fact-checking,
caregiver/educator review, rights clearance, final edits, and publishing. The
render command is separate so a person can review the draft first. It creates a
local MP4 and never uploads to YouTube.

By default, the three model-backed roles use Claude through the Anthropic API.
This requires an API key and is billed separately from a Claude chat
subscription. Set `--provider ollama` to run all three roles on a local Ollama
model with no per-request AI charge; the client refuses non-loopback Ollama
endpoints. Speech uses local espeak-ng/espeak. YouTube Data API discovery has a
free quota and requires a Google API key; script generation and rendering do
not require that YouTube key.

## Example lesson

`examples/ask-before-borrowing.json` is a short original manners lesson. It
models asking before borrowing and accepting "no" kindly; review it for the
intended age group before production.
