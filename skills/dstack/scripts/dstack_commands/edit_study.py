"""Video editing craft study, cut-seam dissection, reusable editing skill compiler, and next-project edit audit.

Pure Python 3.12 stdlib (+ optional FFmpeg for local A/V cut-seam probing and optional
live 1P Google Gemini 4 multimodal video+audio analysis via v1beta/interactions).

Follows dstack's offline-by-default / explicit-live contract:
- `--backend local` (default): Zero network calls. Parses curated URL/file study lists,
  flags truncated/broken/missing links without halting, probes local video files for real
  visual cuts + audio lead/lag (J-cut / beat-hit / L-cut / pause valleys), merges built-in
  or prior playbooks, compiles an installable reusable editing skill (`SKILL.md` +
  `skill.toml` + `references/`), and renders an offline zero-CDN Cut-Seam Study Room HTML.
- `--backend gemini`: Watches public YouTube URLs and uploaded local videos WITH SOUND ON
  using Gemini 4 (`gemini-4-hydrogen` default; `v1beta/interactions`), extracting structured
  editorial choices (removal test, why it works, when to skip, how to spot in another edit,
  and before/after cut-seam pulls) while flagging inaccessible links and continuing.
"""

from __future__ import annotations

import copy
import html
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import time
import urllib.error
import urllib.request
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from .critique import lint_critique
from .temporal import (
    decode_audio_mono,
    load_edit_plan,
    probe_video_metadata,
)

SCHEMA_VERSION = "dstack.edit-study/v1"
DEFAULT_GEMINI_MODEL = "gemini-4-hydrogen"
_INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
_API_REVISION = "2026-05-20"

VIDEO_EXTENSIONS = frozenset({".mp4", ".webm", ".mov", ".mkv", ".avi", ".m4v", ".mpeg", ".mpg"})
LIST_EXTENSIONS = frozenset({".md", ".txt", ".json"})
_MIN_PAUSE_SEC = 0.22

PULL_MECHANISMS: dict[str, str] = {
    "object-anchor": "Same physical object stays in a consistent screen region across an angle or scale change.",
    "motion-match": "Action velocity and trajectory from shot A continue smoothly into shot B across the splice.",
    "sound-lead-j-cut": "Incoming audio (voice, room shift, or SFX) enters before the picture cuts, pulling eyes forward.",
    "sound-carry-l-cut": "Outgoing audio bridges over the incoming shot, tying the new image to the prior thought.",
    "beat-anticipation": "Cut enters slightly before a music transient so visual action impact lands squarely on the beat.",
    "rhythm-break": "A steady multi-beat cadence is suddenly interrupted by a hold, silence drop, or cutaway for a punchline.",
    "meaning-pause": "A deliberate beat of silence or stillness lets an implication land and shifts the next line's meaning.",
    "causal-need": "Shot A creates a concrete visible or audible problem that shot B resolves (therefore/but, not and-then).",
    "eyeline-match": "Subject gaze or pointer directs attention to the exact zone where the next shot places the answer.",
    "graphic-match": "Shared silhouette, horizon line, or geometric axis carries the eye effortlessly across a scene jump.",
}

CUT_RELATIONS: tuple[str, ...] = (
    "early-pre-beat",
    "on-motion",
    "audio-lead-j-cut",
    "audio-carry-l-cut",
    "pattern-break",
    "post-pause-hold",
    "causal-handoff",
    "hard-cut",
)

_PIVOT_STARTS = frozenset(
    {
        "yet",
        "but",
        "however",
        "instead",
        "except",
        "still",
        "until",
        "nobody",
        "nothing",
        "never",
        "then",
        "actually",
        "meanwhile",
        "suddenly",
        "otherwise",
    }
)

_YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_GENERIC_CHOICE_ID_RE = re.compile(r"^(?:choice|item|pattern|rule|cut|edit|tip|technique)[-_]?\d+$", re.IGNORECASE)
_NUMBERED_HEADER_RE = re.compile(r"^\s*(?:##+\s*)?(?:\d{1,3})\s*[/.)—:-]\s*(.+?)\s*$")
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_URL_TOKEN_RE = re.compile(
    r"(?:https?://\S+|(?:www\.|m\.)?(?:youtube\.com|youtu\.be)/\S+|files/[A-Za-z0-9_-]+)",
    re.IGNORECASE,
)


def _slugify(value: str, fallback: str = "choice") -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (value or "").strip().lower()).strip("-")
    return slug[:64] or fallback


def _safe_json_script(payload: Any) -> str:
    return json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")


def _resolve_gemini_api_key() -> str:
    return (
        os.environ.get("GEMINI_API_KEY")
        or os.environ.get("GOOGLE_API_KEY")
        or os.environ.get("GEMINI_ACCESS_TOKEN")
        or ""
    )


def _normalize_timestamp_offset(raw: str | float | int | None) -> str | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, (int, float)):
        val = float(raw)
        if val < 0:
            raise ValueError(f"Offset must be non-negative, got {raw}")
        return f"{val:g}s"
    s = str(raw).strip().lower()
    if not s:
        return None
    if re.fullmatch(r"\d+(?:\.\d+)?s", s):
        return s
    if re.fullmatch(r"\d+(?:\.\d+)?", s):
        return f"{s}s"
    # Support MM:SS or HH:MM:SS
    parts = s.split(":")
    if len(parts) in (2, 3) and all(re.fullmatch(r"\d+(?:\.\d+)?", p) for p in parts):
        nums = [float(p) for p in parts]
        secs = nums[0] * 60.0 + nums[1] if len(nums) == 2 else nums[0] * 3600.0 + nums[1] * 60.0 + nums[2]
        return f"{secs:g}s"
    raise ValueError(f"Invalid video offset '{raw}'; use seconds like '45s' or '01:15'.")


# ---------------------------------------------------------------------------
# Built-in Pacing & Story Seed Canon (02-05 verified live with sound on via Gemini 4;
# 01 keeps honest curated_canon_seed provenance with verified URL & sound profile)
# ---------------------------------------------------------------------------

PACING_AND_STORY_CANON: dict[str, Any] = {
    "title": "Pacing and Story",
    "guiding_question": "When do you cut, pause, or let a beat land?",
    "choices": [
        {
            "id": "01-compressing-an-action",
            "title": "Compressing an Action",
            "category": "pacing-and-story",
            "source_ref": {
                "title": "The Power of SIMPLE Editing",
                "creator": "Andrew",
                "source": "https://www.youtube.com/watch?v=pdLEHfkwgV8",
                "timestamps": ["00:03-00:05", "00:45-00:52", "00:53-00:58"],
                "provenance": "curated_canon_seed",
            },
            "editors_choice": (
                "Skip repeated middle steps of a physical action (such as brushing teeth, cutting paper, or making tea) "
                "and keep the same object in view in a matching screen zone as you switch camera angles."
            ),
            "what_breaks_if_removed": (
                "Showing every intermediate repetition bleeds narrative momentum; cutting angles without keeping the "
                "shared object in view forces the viewer's eye to hunt across the frame and breaks spatial continuity."
            ),
            "why_it_works": (
                "Viewers mentally fill in omitted routine steps when one persistent physical object anchors both sides "
                "of the splice, turning 8s of process into 1.5s of legible progress while tactile foley glues each jump."
            ),
            "when_to_skip": (
                "Skip compression when the repetition itself is the emotional point (exhaustion, ritual, building "
                "dread) or when an intermediate step introduces a failure that changes the outcome."
            ),
            "how_to_spot": (
                "Watch the rough cut on mute: if 3+ consecutive beats show the same repeated gesture with no state "
                "change, or if an angle cut makes your eye jump to relocate the subject, compress and lock the object anchor."
            ),
            "sound_cues": (
                "Pair compressed angle jumps with close-mic foley hits (drawer pull, toothbrush scrub 00:03-00:05, "
                "cabinet latch, liquid pour, mug sip 00:53-00:58) and dip the beat during analytical pivots (00:52-00:58)."
            ),
            "cut_seams": [
                {
                    "timestamp": "00:53",
                    "before_cut": {
                        "visual": "Wide or medium shot initiates a multi-step routine with the hero object anchored on screen.",
                        "audio": "Initiating close-mic foley (drawer pull, latch, pour) establishes tactile rhythm.",
                        "narrative_state": "Action goal is clear; middle repetitions are predictable.",
                    },
                    "cut_point": {"relation": "on-motion", "audio_offset_ms": 0},
                    "after_cut": {
                        "visual": "New angle or tighter scale holds the exact same object in the same focal zone completing the payoff step.",
                        "audio": "Completion foley snaps onto the final gesture while voiceover bridges the cut.",
                        "narrative_state": "Viewer reads immediate forward progress without spatial hunting.",
                    },
                    "pull_mechanism": "object-anchor",
                    "what_pulls_you_in": "The same physical object stays pinned in view while the angle jumps ahead to the payoff step.",
                }
            ],
            "dstack_checks": ["edit-audit", "motion-pair", "video-qa"],
        },
        {
            "id": "02-cutting-on-the-beat",
            "title": "Cutting on the Beat",
            "category": "pacing-and-story",
            "source_ref": {
                "title": "The ONLY 5 Editing Secrets You Need to Tell Any Story",
                "creator": "Tim Runia",
                "source": "https://www.youtube.com/watch?v=dhpazqW_OaU",
                "timestamps": ["00:15", "00:35", "08:30", "09:06"],
                "provenance": "watched_with_sound",
            },
            "editors_choice": (
                "Cut into the incoming shot 200-350ms early (before the drum transient) so physical action inside the "
                "frame—an eyebrow snap behind a laptop (00:15, replayed 3x at 09:06) or dropping a book to reveal a "
                "face (08:30)—lands squarely on the beat instead of splicing bare frames mechanically on every downbeat."
            ),
            "what_breaks_if_removed": (
                "Splicing directly on the drum hit leaves the viewer's eye still orienting to the new framing when the "
                "transient strikes, making reactions miss the accent; cutting every shot strictly on downbeats turns "
                "the edit into a flat metronome where every frame carries identical weight."
            ),
            "why_it_works": (
                "Entering 200-350ms ahead of the musical accent buys visual cortex re-orientation time so the motion "
                "peak (eyebrow lift, book drop, bag hit) collides directly with the snare/kick transient, fusing "
                "picture and rhythm into one accent."
            ),
            "when_to_skip": (
                "Skip beat accents during unscripted emotional dialogue, documentary testimony, or quiet contemplative "
                "scenes where syncing bodily gestures to a musical grid feels choreographed; cap strict on-beat runs "
                "at 4-6 bars."
            ),
            "how_to_spot": (
                "Inspect timeline cuts against the audio waveform in `video-qa --cues` or `edit-audit`: if every "
                "picture splice aligns vertically with kick/snare peaks for >8s, or if a reaction feels late despite "
                "sitting on a beat, roll the cut 6-12 frames earlier."
            ),
            "sound_cues": (
                "At 00:15 (and 09:06-09:15 breakdown), the mouse-click cut arrives ~250ms before the percussive accent "
                "so the wide-eyed eyebrow snap hits dead-center on the drum transient; at 08:30, the snare lands on the "
                "exact frame the book clears his eyes."
            ),
            "cut_seams": [
                {
                    "timestamp": "00:15",
                    "before_cut": {
                        "visual": "Close-up of Tim's right hand clicking a vertical mouse on the desk.",
                        "audio": "Low-pass beat builds into a sharp mouse click as VO asks 'Should I use this shot?'",
                        "narrative_state": "Rising hesitation as Tim scrubs through messy timeline clips.",
                    },
                    "cut_point": {"relation": "early-pre-beat", "audio_offset_ms": -250},
                    "after_cut": {
                        "visual": "Medium close-up behind open MacBook: tense gaze holds ~250ms before eyebrows snap upward on the beat.",
                        "audio": "Percussive accent strikes simultaneously with the eyebrow lift.",
                        "narrative_state": "Comic shock peaks directly on the musical accent, locking viewer attention.",
                    },
                    "pull_mechanism": "beat-anticipation",
                    "what_pulls_you_in": "Cutting ~250ms early puts Tim's face on screen ahead of the drum hit so micro-anticipation resolves right on the eyebrow snap.",
                },
                {
                    "timestamp": "08:30",
                    "before_cut": {
                        "visual": "Wide sunset shot kicking a hard case onto pavement on a musical transient.",
                        "audio": "Upbeat groove hits a kick/snare accent as the case strikes the ground.",
                        "narrative_state": "Setting up physical action landing on the beat.",
                    },
                    "cut_point": {"relation": "early-pre-beat", "audio_offset_ms": -200},
                    "after_cut": {
                        "visual": "Static gray-wall medium shot: Tim pops up holding an open book over his face, then drops it to reveal raised eyebrows on the snare.",
                        "audio": "Snare transient lands on the exact frame the book clears his eyes.",
                        "narrative_state": "Proves intra-shot action carries sharper rhythmic pop than a bare frame splice.",
                    },
                    "pull_mechanism": "beat-anticipation",
                    "what_pulls_you_in": "Entering with his face hidden behind the book builds a split-second reveal that snaps open on the snare.",
                },
            ],
            "dstack_checks": ["edit-audit", "video-qa", "audio-flex", "listen-room"],
        },
        {
            "id": "03-landing-a-joke",
            "title": "How to Land a Joke (Break the Steady Pace)",
            "category": "pacing-and-story",
            "source_ref": {
                "title": "How to Edit like a GOD",
                "creator": "Sleepy Charlie",
                "source": "https://www.youtube.com/watch?v=D6N_0QChktI",
                "timestamps": ["06:53", "06:57", "07:54", "07:59", "08:02", "08:05"],
                "provenance": "watched_with_sound",
            },
            "editors_choice": (
                "Establish 4s of steady upbeat rhythm (07:54-07:58 Q11 'Are you happy?'), then let the seated clone "
                "rupture the cadence by shouting 'NO!' (07:59) while cutting the music dead; hold a 2.2s deadpan stare "
                "before 'He's fine.' (08:02) and hold 2.5s more for the quiet double-tag 'I think.' (08:05)—or cut "
                "rising promo music dead into one sour guitar strum and 1.8s groan (06:57-06:59)."
            ),
            "what_breaks_if_removed": (
                "Leaving music running softly under 'NO!' or the off-key strum turns the rupture into routine banter; "
                "cutting away right after 'He's fine.' (08:03) or right after the sour strum clips the awkward decay "
                "and erases the escalating second punchline ('I think.')."
            ),
            "why_it_works": (
                "Steady tempo and predictable phrasing lull the viewer's internal clock; killing music on the exact "
                "outburst transient breaks narrative and rhythmic expectation simultaneously, and holding the locked "
                "camera across two pauses lets shock settle and then undercuts the denial."
            ),
            "when_to_skip": (
                "Skip multi-second post-punchline holds or self-sabotaging musical clunkers in urgent operational "
                "demos, sincere brand spots, or short-form hooks where viewers swipe away during static holds."
            ),
            "how_to_spot": (
                "Inspect the punchline beat in `script-rehearse` or `edit-audit`: if a joke shares the same shot "
                "duration, WPM, and continuous ducked music bed as the 3 setup beats before it—or cuts to black within "
                "15 frames of a deadpan save—mute the track and hold the reaction."
            ),
            "sound_cues": (
                "Steady synth-and-drum groove (07:54-07:58) -> abrupt music mute on loud 'NO!' (07:59) -> 1.8s dead "
                "air with faint mouse clicks -> hesitant pluck loop (08:01) -> flat 'He's fine.' (08:02) -> 2.5s "
                "silence -> quiet 'I think.' (08:05)."
            ),
            "cut_seams": [
                {
                    "timestamp": "07:59",
                    "before_cut": {
                        "visual": "Locked two-shot: red-hoodie Charlie facing left toward his seated double at the monitor.",
                        "audio": "Steady upbeat synth/drum groove under routine question ('I don't know, are you happy?').",
                        "narrative_state": "Polite, predictable wrap-up of the final Q&A beat.",
                    },
                    "cut_point": {"relation": "pattern-break", "audio_offset_ms": 0},
                    "after_cut": {
                        "visual": "Same locked two-shot held motionless as Charlie slowly turns his eyes back to the lens.",
                        "audio": "Music cuts dead on 'NO!' into ~1.8s silence + faint clicks before hesitant plucks creep back at 08:01.",
                        "narrative_state": "Sudden emotional rupture leaving the host stunned and setting up 'He's fine.' / 'I think.'",
                    },
                    "pull_mechanism": "rhythm-break",
                    "what_pulls_you_in": "Killing the music on the shout creates an acoustic cliff-edge that pins attention to Charlie's slow turn toward the lens.",
                },
                {
                    "timestamp": "06:57",
                    "before_cut": {
                        "visual": "Overhead spotlight wide shot stacking giant red words ('REAL / Authentic / Cinematic') over acoustic guitar.",
                        "audio": "Swelling soulful promo song under emphatic VO cadence.",
                        "narrative_state": "Earnest pitch climbing toward an expected musical payoff.",
                    },
                    "cut_point": {"relation": "pattern-break", "audio_offset_ms": -150},
                    "after_cut": {
                        "visual": "Same spotlight frame with all four giant red words frozen over his slumping shoulders for 1.8s before hard-cutting to a macro mouse wheel at 07:00.",
                        "audio": "Backing track cuts dead ~150ms before one flat acoustic strum and a defeated 'uhh' groan.",
                        "narrative_state": "Comedic deflation turning hype typography into self-mockery before snapping back on the downbeat.",
                    },
                    "pull_mechanism": "beat-anticipation",
                    "what_pulls_you_in": "Four escalating beat-locked words promise a grand chord, so dropping the track into one sour strum flips expectation into a laugh.",
                },
            ],
            "dstack_checks": ["edit-audit", "script-rehearse", "listen-room"],
        },
        {
            "id": "04-when-to-leave-a-pause",
            "title": "When to Leave a Pause (Cut-Then-Restore Meaning Test)",
            "category": "pacing-and-story",
            "source_ref": {
                "title": "My Edits Have 100M+ Views. Here's How I Know When to Cut.",
                "creator": "Tommy DeWitt",
                "source": "https://www.youtube.com/watch?v=o1kDjW1xXSQ",
                "timestamps": ["06:11", "06:17", "08:39", "08:49", "08:55"],
                "provenance": "watched_with_sound",
            },
            "editors_choice": (
                "Cut every pause tightly first on a test pass, listen back, and restore the pause whenever cutting it "
                "changes what the line means: in Evan's trail-cutoff confession (08:39-08:59), hold a 3.5s ragged-breath "
                "pause after 'We are going to miss the cut off' and a 5s jacket-rustle exhale after 'Mildly disappointed "
                "but' before 'So proud of her though' cuts to Nova (08:55)—whereas in Evan & Cassie's banter "
                "(06:11-06:17), strip every air gap between lines and hold only the silent car glare at 06:18."
            ),
            "what_breaks_if_removed": (
                "Ripple-deleting the 3.5s and 5s silences at 08:42-08:54 collapses Evan's grief-to-gratitude turn into "
                "a brisk, stoic debrief that reads as polite sportsmanship; conversely, leaving natural interview gaps "
                "inside 06:11-06:17 kills the rapid call-and-response wit between Evan and Cassie."
            ),
            "why_it_works": (
                "Silence carries semantic subtext when backed by diegetic breath, wind, and spare piano: a 5s gap "
                "after the dangling conjunction 'but' makes 'Mildly disappointed' read as masked heartbreak, earning "
                "the quiet emotional release when the cut lands on Nova's upturned face."
            ),
            "when_to_skip": (
                "Skip holding multi-second pauses when the gap holds dead logistical air with no micro-expression, "
                "acoustic tension, or subtext shift, or during rapid comedic call-and-response volleys (06:11-06:17)."
            ),
            "how_to_spot": (
                "Scan dialogue waveforms and `edit-audit` on `<project>/script.srt` for both 0ms smashes before pivot "
                "words ('Yet', 'But', 'Nobody') and 2-5s gaps after trailing conjunctions ('but', 'though'); duplicate "
                "the track, cut the gap out, and restore it if the line turns glib."
            ),
            "sound_cues": (
                "At 08:42-08:55, keep natural breath, heavy sigh (08:45), soft sustained piano entry (08:45), and "
                "rain-jacket rustle during the 5s hold—never hard-mute room tone to digital zero."
            ),
            "cut_seams": [
                {
                    "timestamp": "08:55",
                    "before_cut": {
                        "visual": "Tight backlit low-angle profile of Evan slumped over trekking poles against blurred trees (08:41-08:55).",
                        "audio": "5s pause of labored breath and jacket rustle after 'Mildly disappointed but' (08:49-08:54), resolving into whispered 'So proud of her though' over sustained piano.",
                        "narrative_state": "Internal heartbreak pivots during the silence into quiet pride for an off-screen partner.",
                    },
                    "cut_point": {"relation": "post-pause-hold", "audio_offset_ms": 200},
                    "after_cut": {
                        "visual": "Eye-level medium close-up of Nova in her orange vest gazing upward as Evan's gloved hand strokes her chin (08:55-08:59).",
                        "audio": "Sustained piano chord bridges across the splice as Evan softly exhales his closing reflection.",
                        "narrative_state": "Visual payoff on Nova validates the emotional turn earned during the 5s pause.",
                    },
                    "pull_mechanism": "meaning-pause",
                    "what_pulls_you_in": "The 5s silence after 'but' and sudden shift to 'So proud of her though' create immediate emotional need to see Nova's face.",
                }
            ],
            "dstack_checks": ["edit-audit", "script-rehearse", "listen-room"],
        },
        {
            "id": "05-setting-up-the-next-feature",
            "title": "Setting Up the Next Feature (Causal Need Chain)",
            "category": "pacing-and-story",
            "source_ref": {
                "title": "This Is How You Should Actually Make Launch Videos",
                "creator": "Y Combinator",
                "source": "https://www.youtube.com/watch?v=v12aSIZIXUs",
                "timestamps": ["13:00", "13:20", "13:49", "35:42", "35:52", "36:04", "36:14"],
                "provenance": "watched_with_sound",
            },
            "editors_choice": (
                "Let Feature 1 intentionally trigger a sensory or conceptual problem that forces Feature 2: in Farza's "
                "hands-free Clickie demo (35:42-36:21), launch AC/DC's 'Back in Black' in Spotify at disruptive volume "
                "(35:52-36:01) while wincing and cupping ears so turning it down 50% by voice (36:04) arrives as relief "
                "and clears vocal headroom for the Stripe revenue check (36:14); similarly, let basic Apple Notes "
                "dictation expose its blank-page limitation (13:20-13:35) before revealing 'screen-aware dictation' (13:49)."
            ),
            "what_breaks_if_removed": (
                "Pre-mixing Spotify at a polite background level or skipping the 'many products already do this' "
                "objection degrades the sequence into disconnected parlor tricks ('and it also does X') where skeptical "
                "viewers bounce because Feature 1 never made them want Feature 2."
            ),
            "why_it_works": (
                "Causal friction ('therefore / but') makes the viewer feel the exact acoustic clash or blank-page "
                "objection in real time; the sharp 50% gain drop at 36:04 acts as an audible reset signaling room "
                "cleared for the next beat, turning a spec list into an inevitable story."
            ),
            "when_to_skip": (
                "Skip self-sabotaging setup beats when you have under 10s total, when audiences suffer category fatigue "
                "and need the headline differentiator in frame 1, or in compliance demos where staged errors undermine trust."
            ),
            "how_to_spot": (
                "Read consecutive feature blocks in `script-rehearse` or `edit.json`: if beats connect only via "
                "'And it also does X'—or if you can swap Feature B and Feature C without breaking causality—rewrite "
                "the end of Feature A to create visible or audible friction Feature B resolves."
            ),
            "sound_cues": (
                "1.5s processing pause (35:51-35:52) -> high-gain AC/DC drums/guitars colliding with speech "
                "(35:52-36:01) -> Clickie TTS confirmation + immediate 50% music gain drop (36:04-36:05) -> quiet "
                "background riff under the Stripe '$140 in a day' reveal (36:14-36:21)."
            ),
            "cut_seams": [
                {
                    "timestamp": "36:04",
                    "before_cut": {
                        "visual": "Spotify 'Back in Black' screen fills desktop while Farza grimaces and holds both hands beside his ears in the webcam bubble (35:52-36:01).",
                        "audio": "Loud rock drums and guitar riff compete directly with Farza pleading 'turn it down in Spotify 50%, it's so loud.'",
                        "narrative_state": "Feature 1 succeeded—and created immediate acoustic friction demanding a hands-free fix.",
                    },
                    "cut_point": {"relation": "causal-handoff", "audio_offset_ms": 0},
                    "after_cut": {
                        "visual": "Same single-take screen; Farza lifts his head, flashes two thumbs-up, and pivots straight into opening Chrome/Stripe ($140.00 at 36:14).",
                        "audio": "Clickie confirms 'Lowering Spotify to 50%' as AC/DC snaps to half volume, restoring clear vocal headroom.",
                        "narrative_state": "Feature 2 resolves Feature 1's friction and opens an uncluttered lane for Feature 3.",
                    },
                    "pull_mechanism": "causal-need",
                    "what_pulls_you_in": "Experiencing the overpowering rock track makes the 50% voice attenuation arrive as instant sensory relief rather than an arbitrary demo item.",
                },
                {
                    "timestamp": "13:49",
                    "before_cut": {
                        "visual": "Apple Notes fills with standard dictated text (13:00-13:19), followed by Farza conceding 'many products already do this' and naming the blank-page problem.",
                        "audio": "Dry studio commentary voices the skeptical viewer's dismissal ('nothing special about this') over a brief pause.",
                        "narrative_state": "Baseline feature's limitation creates specific curiosity for what could solve not knowing what to write.",
                    },
                    "cut_point": {"relation": "causal-handoff", "audio_offset_ms": 0},
                    "after_cut": {
                        "visual": "Outdoor laptop shot as Farza pinches fingers together on the subtitle flash 'screen-aware dictation.'",
                        "audio": "Ambient synth pad returns beneath the two-word feature reveal.",
                        "narrative_state": "Differentiated flagship feature lands as the exact cure for the stated bottleneck.",
                    },
                    "pull_mechanism": "causal-need",
                    "what_pulls_you_in": "Naming the audience's unspoken objection first earns 15s of trust and frames the next feature as the direct answer.",
                },
            ],
            "dstack_checks": ["edit-audit", "script-rehearse", "listen-room", "motion-pair"],
        },
    ],
}

BUILT_IN_SEEDS: dict[str, dict[str, Any]] = {
    "pacing-and-story": PACING_AND_STORY_CANON,
}


# ---------------------------------------------------------------------------
# Source List Parsing & Resilient Link Validation
# ---------------------------------------------------------------------------


def _looks_like_url_or_uri(text: str) -> bool:
    s = text.strip()
    if not s:
        return False
    low = s.lower()
    return (
        low.startswith(("http://", "https://", "files/"))
        or low.startswith(("youtube.com/", "www.youtube.com/", "m.youtube.com/", "youtu.be/"))
        or bool(_MD_LINK_RE.search(s))
    )


def _extract_url_from_line(line: str) -> tuple[str | None, str | None]:
    """Return (url, optional_label) from a text/markdown line if it contains a link."""
    s = line.strip().lstrip("-*• ").strip()
    m_md = _MD_LINK_RE.search(s)
    if m_md:
        return m_md.group(2).strip(), m_md.group(1).strip()
    m_url = _URL_TOKEN_RE.search(s)
    if m_url:
        url = m_url.group(0).rstrip(".,);]>\"'")
        rem = (s[: m_url.start()] + " " + s[m_url.end() :]).strip(" -—:|")
        return url, rem or None
    return None, None


def _parse_markdown_or_text_study_list(text: str, *, origin: str = "<inline>") -> dict[str, Any]:
    """Parse curated study lists (numbered blocks, bullets, or raw URL lines) into normalized source entries."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").splitlines()
    title = ""
    guiding_question = ""
    sources: list[dict[str, Any]] = []

    current: dict[str, Any] | None = None
    in_numbered_mode = any(_NUMBERED_HEADER_RE.match(ln) for ln in lines)

    def _flush() -> None:
        nonlocal current
        if current is None:
            return
        if current.get("raw_source") or current.get("topic") or current.get("seed_note"):
            sources.append(current)
        current = None

    for raw_ln in lines:
        ln = raw_ln.strip()
        if not ln:
            continue
        if ln.startswith("#") and not _NUMBERED_HEADER_RE.match(ln):
            heading = ln.lstrip("#").strip()
            if not title:
                title = heading
            elif heading.endswith("?") and not guiding_question:
                guiding_question = heading
            continue

        m_num = _NUMBERED_HEADER_RE.match(ln)
        if m_num:
            _flush()
            topic = m_num.group(1).strip()
            current = {
                "slot": len(sources) + 1,
                "topic": topic,
                "raw_source": "",
                "source_title": "",
                "creator": "",
                "seed_note": "",
                "origin": origin,
            }
            continue

        if current is not None:
            url, extra = _extract_url_from_line(ln)
            if url and not current["raw_source"]:
                current["raw_source"] = url
                if extra and not current["source_title"]:
                    current["source_title"] = extra
                continue
            # Check for "Video Title / Creator" credit line when we haven't captured title/creator yet
            if "/" in ln and not current["source_title"] and not ln.lower().startswith(("http", "files/")):
                left, right = ln.rsplit("/", 1)
                if left.strip() and right.strip() and len(right.strip().split()) <= 5:
                    current["source_title"] = left.strip()
                    current["creator"] = right.strip()
                    continue
            # Otherwise treat as seed note / craft takeaway
            current["seed_note"] = f"{current['seed_note']} {ln}".strip() if current["seed_note"] else ln
            continue

        # Before first numbered entry (or in flat URL-per-line mode)
        url, extra = _extract_url_from_line(ln)
        if url:
            sources.append(
                {
                    "slot": len(sources) + 1,
                    "topic": extra or "",
                    "raw_source": url,
                    "source_title": extra or "",
                    "creator": "",
                    "seed_note": "",
                    "origin": origin,
                }
            )
            continue

        # Local video file path on its own line
        if Path(ln).suffix.lower() in VIDEO_EXTENSIONS:
            sources.append(
                {
                    "slot": len(sources) + 1,
                    "topic": Path(ln).stem,
                    "raw_source": ln,
                    "source_title": Path(ln).stem,
                    "creator": "",
                    "seed_note": "",
                    "origin": origin,
                }
            )
            continue

        # Preamble metadata (e.g. "pacing and story" / "when do you cut, pause, or let a beat land?")
        if in_numbered_mode or not sources:
            clean_meta = ln.strip("“”\"'")
            if not title and not clean_meta.endswith("?") and len(clean_meta) <= 90:
                title = clean_meta
            elif clean_meta.endswith("?") and not guiding_question:
                guiding_question = clean_meta

    _flush()
    return {"title": title, "guiding_question": guiding_question, "sources": sources}


def parse_study_sources(
    inputs: Sequence[str | Path],
    *,
    inline_text: str | None = None,
) -> dict[str, Any]:
    """Parse CLI positional args (URLs, local video paths, .md/.txt/.json study lists) and optional inline text."""
    title = ""
    guiding_question = ""
    sources: list[dict[str, Any]] = []

    if inline_text and inline_text.strip():
        parsed = _parse_markdown_or_text_study_list(inline_text, origin="<inline>")
        title = title or parsed["title"]
        guiding_question = guiding_question or parsed["guiding_question"]
        sources.extend(parsed["sources"])

    for raw in inputs:
        s = str(raw).strip()
        if not s:
            continue
        if _looks_like_url_or_uri(s):
            url, label = _extract_url_from_line(s)
            sources.append(
                {
                    "slot": len(sources) + 1,
                    "topic": label or "",
                    "raw_source": url or s,
                    "source_title": label or "",
                    "creator": "",
                    "seed_note": "",
                    "origin": "cli",
                }
            )
            continue

        p = Path(s)
        ext = p.suffix.lower()
        if p.is_file() and ext in LIST_EXTENSIONS:
            text = p.read_text(encoding="utf-8")
            if ext == ".json":
                payload = json.loads(text)
                if isinstance(payload, dict):
                    title = title or str(payload.get("title") or "")
                    guiding_question = guiding_question or str(
                        payload.get("guiding_question") or payload.get("question") or ""
                    )
                    raw_items = payload.get("sources") or payload.get("links") or []
                elif isinstance(payload, list):
                    raw_items = payload
                else:
                    raise ValueError(f"Unsupported JSON study list in {p}")
                for item in raw_items:
                    if isinstance(item, str):
                        sources.append(
                            {
                                "slot": len(sources) + 1,
                                "topic": "",
                                "raw_source": item.strip(),
                                "source_title": "",
                                "creator": "",
                                "seed_note": "",
                                "origin": str(p),
                            }
                        )
                    elif isinstance(item, dict):
                        src_val = str(
                            item.get("url") or item.get("source") or item.get("path") or item.get("raw_source") or ""
                        ).strip()
                        sources.append(
                            {
                                "slot": len(sources) + 1,
                                "topic": str(item.get("topic") or item.get("name") or ""),
                                "raw_source": src_val,
                                "source_title": str(item.get("source_title") or item.get("title") or ""),
                                "creator": str(item.get("creator") or item.get("author") or ""),
                                "seed_note": str(item.get("seed_note") or item.get("note") or ""),
                                "start_offset": item.get("start_offset"),
                                "end_offset": item.get("end_offset"),
                                "origin": str(p),
                            }
                        )
            else:
                parsed = _parse_markdown_or_text_study_list(text, origin=str(p))
                title = title or parsed["title"]
                guiding_question = guiding_question or parsed["guiding_question"]
                sources.extend(parsed["sources"])
            continue

        # Local video file (existing or missing—validate_source flags missing files without crashing!)
        sources.append(
            {
                "slot": len(sources) + 1,
                "topic": p.stem if ext in VIDEO_EXTENSIONS else "",
                "raw_source": s,
                "source_title": p.stem if ext in VIDEO_EXTENSIONS else "",
                "creator": "",
                "seed_note": "",
                "origin": "cli",
            }
        )

    for idx, src in enumerate(sources, start=1):
        src["slot"] = idx
    return {"title": title, "guiding_question": guiding_question, "sources": sources}


def _parse_youtube_timestamp_param(raw_t: str) -> str | None:
    s = raw_t.strip().lower()
    if not s:
        return None
    if re.fullmatch(r"\d+", s):
        return f"{s}s"
    m = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", s)
    if m and any(m.groups()):
        h = int(m.group(1) or 0)
        mn = int(m.group(2) or 0)
        sec = int(m.group(3) or 0)
        return f"{h * 3600 + mn * 60 + sec}s"
    return None


def validate_source(entry: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize one study source entry without making network calls."""
    raw = str(entry.get("raw_source") or "").strip()
    if not raw:
        return {
            "ok": False,
            "source_kind": "missing",
            "normalized_source": "",
            "reason_code": "missing_url",
            "reason": "Entry has no video URL or local file path.",
        }

    # Gemini Files API URI
    if raw.startswith("files/") or "generativelanguage.googleapis.com/files/" in raw or "/v1beta/files/" in raw:
        m = re.search(r"files/([A-Za-z0-9_-]+)", raw)
        if not m:
            return {
                "ok": False,
                "source_kind": "gemini_file",
                "normalized_source": raw,
                "reason_code": "invalid_url",
                "reason": f"Malformed Gemini Files URI: '{raw}'.",
            }
        return {
            "ok": True,
            "source_kind": "gemini_file",
            "normalized_source": f"https://generativelanguage.googleapis.com/files/{m.group(1)}",
            "reason_code": None,
            "reason": None,
        }

    # URL detection (including bare youtube.com / youtu.be links)
    low = raw.lower()
    is_url = low.startswith(("http://", "https://")) or low.startswith(
        ("youtube.com/", "www.youtube.com/", "m.youtube.com/", "youtu.be/")
    )
    if is_url:
        if "…" in raw or "..." in raw or "\u2026" in raw:
            return {
                "ok": False,
                "source_kind": "url",
                "normalized_source": raw,
                "reason_code": "truncated_url",
                "reason": (
                    f"Link '{raw}' is truncated (contains an ellipsis). Replace with the full public video URL "
                    "(YouTube IDs are 11 characters)."
                ),
            }
        full_url = raw if low.startswith(("http://", "https://")) else f"https://{raw}"
        parsed = urlparse(full_url)
        host = (parsed.hostname or "").lower()
        if not host or "." not in host:
            return {
                "ok": False,
                "source_kind": "url",
                "normalized_source": raw,
                "reason_code": "invalid_url",
                "reason": f"Malformed URL host in '{raw}'.",
            }
        if host in ("youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"):
            qs = parse_qs(parsed.query)
            vid = ""
            if host == "youtu.be":
                vid = parsed.path.strip("/").split("/")[0]
            elif parsed.path.startswith("/watch"):
                vid = (qs.get("v") or [""])[0]
            elif parsed.path.startswith(("/shorts/", "/embed/", "/live/")):
                parts = [p for p in parsed.path.split("/") if p]
                vid = parts[1] if len(parts) >= 2 else ""
            if not vid:
                return {
                    "ok": False,
                    "source_kind": "youtube",
                    "normalized_source": full_url,
                    "reason_code": "invalid_youtube_url",
                    "reason": f"YouTube URL '{raw}' does not contain a watch/shorts video ID.",
                }
            if not _YOUTUBE_ID_RE.fullmatch(vid):
                code = "truncated_url" if len(vid) < 11 else "invalid_youtube_id"
                return {
                    "ok": False,
                    "source_kind": "youtube",
                    "normalized_source": full_url,
                    "reason_code": code,
                    "reason": (
                        f"YouTube video ID '{vid}' has length {len(vid)} (expected 11 valid characters). "
                        "Provide the full public YouTube watch URL."
                    ),
                }
            start_hint = _parse_youtube_timestamp_param((qs.get("t") or qs.get("start") or [""])[0])
            return {
                "ok": True,
                "source_kind": "youtube",
                "video_id": vid,
                "normalized_source": f"https://www.youtube.com/watch?v={vid}",
                "start_offset_hint": start_hint,
                "reason_code": None,
                "reason": None,
            }

        # Non-YouTube web URL: Gemini Interactions API video URI supports public YouTube URLs or uploaded Files API videos
        return {
            "ok": False,
            "source_kind": "external_url",
            "normalized_source": full_url,
            "reason_code": "unsupported_video_host",
            "reason": (
                f"URL '{full_url}' is not a YouTube URL or Gemini File URI. Download the video locally and pass "
                "the local .mp4/.webm path to watch it with sound on."
            ),
        }

    # Local filesystem path
    p = Path(raw).expanduser()
    if not p.is_file():
        return {
            "ok": False,
            "source_kind": "local_video",
            "normalized_source": str(p),
            "reason_code": "file_not_found",
            "reason": f"Local video file not found: '{raw}'.",
        }
    if p.suffix.lower() not in VIDEO_EXTENSIONS:
        return {
            "ok": False,
            "source_kind": "local_file",
            "normalized_source": str(p.resolve()),
            "reason_code": "unsupported_media",
            "reason": f"Unsupported media extension '{p.suffix}' for '{p.name}'. Expected one of {sorted(VIDEO_EXTENSIONS)}.",
        }
    return {
        "ok": True,
        "source_kind": "local_video",
        "normalized_source": str(p.resolve()),
        "reason_code": None,
        "reason": None,
    }


# ---------------------------------------------------------------------------
# Offline Local A/V Cut-Seam & Pause Probing (Pure Stdlib + FFmpeg)
# ---------------------------------------------------------------------------


def _detect_visual_cuts(
    video_path: Path,
    *,
    sample_fps: float = 8.0,
    cut_delta_threshold: float = 26.0,
    min_gap_sec: float = 0.35,
) -> list[dict[str, Any]]:
    """Detect hard visual cuts in downsampled raw RGB frames from FFmpeg.

    A cut is one jump: it changes far more than the frame pairs on either side of it. A fade or a fast pan changes
    as much in the neighboring pairs, so it is not a cut.
    """
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return []
    w, h = 96, 54
    frame_bytes = w * h * 3
    proc = subprocess.run(
        [
            ffmpeg,
            "-v",
            "error",
            "-i",
            str(video_path),
            "-vf",
            f"fps={sample_fps},scale={w}:{h}",
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "pipe:1",
        ],
        capture_output=True,
    )
    if proc.returncode != 0 or not proc.stdout:
        return []

    raw = proc.stdout
    n_frames = len(raw) // frame_bytes
    if n_frames < 2:
        return []

    # Mean difference between each frame and the one before it, from every 3rd byte for speed.
    frames = memoryview(raw)
    diffs = [0.0]
    for idx in range(1, n_frames):
        prev = frames[(idx - 1) * frame_bytes : idx * frame_bytes : 3]
        cur = frames[idx * frame_bytes : (idx + 1) * frame_bytes : 3]
        diffs.append(sum(abs(a - b) for a, b in zip(cur, prev)) / (frame_bytes / 3))
    diffs.append(0.0)

    cuts: list[dict[str, Any]] = []
    last_cut_t = -999.0
    for idx in range(1, n_frames):
        t_sec = idx / sample_fps
        neighbor = max(diffs[idx - 1], diffs[idx + 1])
        jumps = diffs[idx] >= cut_delta_threshold and diffs[idx] >= 2.0 * neighbor
        if jumps and (t_sec - last_cut_t) >= min_gap_sec:
            cuts.append({"timestamp_sec": round(t_sec, 3), "visual_jump": round(diffs[idx], 2)})
            last_cut_t = t_sec
    return cuts


def _detect_audio_onsets_and_pauses(media_path: Path) -> dict[str, Any]:
    """Extract audio onset transients and pause/silence valleys (>= _MIN_PAUSE_SEC) from decoded mono audio."""
    rate = 24000
    samples = decode_audio_mono(media_path, rate=rate)
    if not samples:
        return {"onsets_sec": [], "pauses": [], "peak_rms": 0.0, "duration_sec": 0.0}

    hop = rate // 50  # 20ms frames (50 Hz)
    env: list[float] = []
    for i in range(0, len(samples) - hop + 1, hop):
        sq = 0.0
        for j in range(i, i + hop, 2):
            v = samples[j]
            sq += v * v
        env.append(math.sqrt(sq / (hop / 2)))
    if not env:
        return {"onsets_sec": [], "pauses": [], "peak_rms": 0.0, "duration_sec": len(samples) / rate}

    peak_rms = max(env)
    flux = [0.0] + [max(0.0, env[i] - env[i - 1]) for i in range(1, len(env))]
    pos_flux = sorted(f for f in flux if f > 1e-6)
    med_flux = pos_flux[len(pos_flux) // 2] if pos_flux else 1e-5
    onset_thresh = max(peak_rms * 0.14, med_flux * 3.0, 0.008)

    onsets: list[float] = []
    last_onset = -999.0
    for i, f in enumerate(flux):
        t = i * 0.02
        if f >= onset_thresh and (t - last_onset) >= 0.18:
            # Confirm local peak
            nxt = flux[i + 1] if i + 1 < len(flux) else 0.0
            if f >= nxt:
                onsets.append(round(t, 3))
                last_onset = t

    # Detect silence/pause valleys (RMS < 8% of peak and < 0.02 for >= 220ms)
    quiet_thresh = max(0.003, min(0.025, peak_rms * 0.10))
    pauses: list[dict[str, float]] = []
    start_idx: int | None = None
    for i, e in enumerate(env):
        if e <= quiet_thresh:
            if start_idx is None:
                start_idx = i
        else:
            if start_idx is not None:
                dur = (i - start_idx) * 0.02
                if dur >= _MIN_PAUSE_SEC:
                    pauses.append(
                        {
                            "start_sec": round(start_idx * 0.02, 3),
                            "end_sec": round(i * 0.02, 3),
                            "duration_sec": round(dur, 3),
                        }
                    )
                start_idx = None
    if start_idx is not None:
        dur = (len(env) - start_idx) * 0.02
        if dur >= _MIN_PAUSE_SEC:
            pauses.append(
                {
                    "start_sec": round(start_idx * 0.02, 3),
                    "end_sec": round(len(env) * 0.02, 3),
                    "duration_sec": round(dur, 3),
                }
            )

    return {
        "onsets_sec": onsets,
        "pauses": pauses,
        "peak_rms": round(peak_rms, 4),
        "duration_sec": round(len(samples) / rate, 3),
    }


def analyze_local_video_seams(video_path: str | Path) -> dict[str, Any]:
    """Probe a local video file for visual cuts, audio stream presence, onsets, pauses, and cut-seam audio lead/lag."""
    p = Path(video_path).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Video file not found: {p}")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        return {
            "ok": False,
            "ffmpeg_available": False,
            "path": str(p),
            "has_audio": None,
            "visual_cuts": [],
            "pauses": [],
            "cut_seams": [],
            "note": "FFmpeg/ffprobe not found on PATH; install FFmpeg for local A/V cut-seam probing.",
        }

    meta = probe_video_metadata(p)
    visual_cuts = _detect_visual_cuts(p)
    audio_info = (
        _detect_audio_onsets_and_pauses(p)
        if meta["has_audio"]
        else {"onsets_sec": [], "pauses": [], "peak_rms": 0.0, "duration_sec": meta["duration_sec"]}
    )

    onsets = audio_info["onsets_sec"]
    pauses = audio_info["pauses"]
    cut_seams: list[dict[str, Any]] = []
    for idx, cut in enumerate(visual_cuts, start=1):
        tc = float(cut["timestamp_sec"])
        # Find nearest audio onset within +-0.8s
        nearest_dt: float | None = None
        for to in onsets:
            dt = to - tc
            if abs(dt) <= 0.80 and (nearest_dt is None or abs(dt) < abs(nearest_dt)):
                nearest_dt = dt
        in_pause = any(ps["start_sec"] - 0.12 <= tc <= ps["end_sec"] + 0.12 for ps in pauses)
        # A sound leads into the next shot unless a whole pause separates it from the cut. Pauses are at least
        # 220ms long, so one that began after the sound and at least that long before the cut ends the lead.
        lead_died = nearest_dt is not None and any(
            tc + nearest_dt < ps["start_sec"] <= tc - _MIN_PAUSE_SEC for ps in pauses
        )

        offset_ms = round(nearest_dt * 1000.0) if nearest_dt is not None else None
        if not meta["has_audio"]:
            relation = "silent-cut"
            pull = "motion-match"
            explanation = "Clip has no audio stream; verify visual continuity or add sound lead."
        elif offset_ms is not None and -800 <= offset_ms <= -120 and not lead_died:
            relation = "audio-lead-j-cut"
            pull = "sound-lead-j-cut"
            explanation = f"Audio transient leads visual cut by {abs(offset_ms)}ms (J-cut / pre-beat anticipation)."
        elif in_pause and (offset_ms is None or abs(offset_ms) > 120):
            relation = "post-pause-hold"
            pull = "meaning-pause"
            explanation = f"Visual cut at {tc:.2f}s sits inside/adjacent to an audible pause valley."
        elif offset_ms is not None and -120 < offset_ms <= 120:
            relation = "early-pre-beat" if offset_ms >= 0 else "on-motion"
            pull = "beat-anticipation"
            explanation = f"Audio onset aligns within {offset_ms:+d}ms of visual cut at {tc:.2f}s."
        elif offset_ms is not None and 120 < offset_ms <= 800:
            relation = "audio-carry-l-cut"
            pull = "sound-carry-l-cut"
            explanation = f"Audio transient lands {offset_ms}ms after visual cut (cut-in-early / L-cut carry)."
        else:
            relation = "hard-cut"
            pull = "object-anchor"
            explanation = f"Hard visual cut at {tc:.2f}s (ΔRGB {cut['visual_jump']}) without nearby audio transient."

        cut_seams.append(
            {
                "timestamp": f"{int(tc // 60):02d}:{tc % 60:05.2f}",
                "timestamp_sec": tc,
                "before_cut": {
                    "visual": f"Shot {idx} outgoing frame before ΔRGB={cut['visual_jump']} transition.",
                    "audio": "Room tone / pause"
                    if in_pause
                    else ("Silent track" if not meta["has_audio"] else "Active audio bed"),
                    "narrative_state": f"End of shot {idx}",
                },
                "cut_point": {"relation": relation, "audio_offset_ms": offset_ms},
                "after_cut": {
                    "visual": f"Shot {idx + 1} incoming frame at {tc:.2f}s.",
                    "audio": (
                        f"Audio transient at {offset_ms:+d}ms relative to splice."
                        if offset_ms is not None
                        else "No transient within ±800ms."
                    ),
                    "narrative_state": f"Opening of shot {idx + 1}",
                },
                "pull_mechanism": pull,
                "what_pulls_you_in": explanation,
            }
        )

    # Shot durations for rhythm monotony check
    boundaries = [0.0] + [float(c["timestamp_sec"]) for c in visual_cuts] + [float(meta["duration_sec"])]
    shot_durations = [
        round(boundaries[i + 1] - boundaries[i], 3)
        for i in range(len(boundaries) - 1)
        if boundaries[i + 1] - boundaries[i] > 0.05
    ]

    return {
        "ok": True,
        "ffmpeg_available": True,
        "path": str(p),
        "duration_sec": meta["duration_sec"],
        "fps": meta["fps"],
        "has_audio": meta["has_audio"],
        "visual_cuts": visual_cuts,
        "shot_durations_sec": shot_durations,
        "audio_onsets_sec": onsets,
        "pauses": pauses,
        "cut_seams": cut_seams,
    }


# ---------------------------------------------------------------------------
# Live Gemini 4 Multimodal Sound-On Video Study (v1beta/interactions)
# ---------------------------------------------------------------------------

_GEMINI_STUDY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["source_accessible", "access_note", "sound_profile", "choices"],
    "properties": {
        "source_accessible": {"type": "boolean"},
        "access_note": {"type": "string"},
        "sound_profile": {
            "type": "object",
            "required": ["audio_heard", "dialogue_cadence", "music_and_sfx", "j_l_cuts_observed"],
            "properties": {
                "audio_heard": {"type": "boolean"},
                "dialogue_cadence": {"type": "string"},
                "music_and_sfx": {"type": "string"},
                "j_l_cuts_observed": {"type": "string"},
            },
        },
        "choices": {
            "type": "array",
            "items": {
                "type": "object",
                "required": [
                    "id",
                    "title",
                    "category",
                    "timestamps",
                    "editors_choice",
                    "what_breaks_if_removed",
                    "why_it_works",
                    "when_to_skip",
                    "how_to_spot",
                    "sound_cues",
                    "cut_seams",
                ],
                "properties": {
                    "id": {"type": "string"},
                    "title": {"type": "string"},
                    "category": {"type": "string"},
                    "timestamps": {"type": "array", "items": {"type": "string"}},
                    "editors_choice": {"type": "string"},
                    "what_breaks_if_removed": {"type": "string"},
                    "why_it_works": {"type": "string"},
                    "when_to_skip": {"type": "string"},
                    "how_to_spot": {"type": "string"},
                    "sound_cues": {"type": "string"},
                    "cut_seams": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": [
                                "timestamp",
                                "before_cut",
                                "cut_point",
                                "after_cut",
                                "pull_mechanism",
                                "what_pulls_you_in",
                            ],
                            "properties": {
                                "timestamp": {"type": "string"},
                                "before_cut": {
                                    "type": "object",
                                    "required": ["visual", "audio", "narrative_state"],
                                    "properties": {
                                        "visual": {"type": "string"},
                                        "audio": {"type": "string"},
                                        "narrative_state": {"type": "string"},
                                    },
                                },
                                "cut_point": {
                                    "type": "object",
                                    "required": ["relation"],
                                    "properties": {
                                        "relation": {"type": "string", "enum": list(CUT_RELATIONS)},
                                        "audio_offset_ms": {"type": ["integer", "null"]},
                                    },
                                },
                                "after_cut": {
                                    "type": "object",
                                    "required": ["visual", "audio", "narrative_state"],
                                    "properties": {
                                        "visual": {"type": "string"},
                                        "audio": {"type": "string"},
                                        "narrative_state": {"type": "string"},
                                    },
                                },
                                "pull_mechanism": {"type": "string", "enum": sorted(PULL_MECHANISMS.keys())},
                                "what_pulls_you_in": {"type": "string"},
                            },
                        },
                    },
                },
            },
        },
    },
}


def _build_gemini_study_prompt(entry: dict[str, Any], *, guiding_question: str = "") -> str:
    context_lines = []
    if guiding_question:
        context_lines.append(f"Guiding question: {guiding_question}")
    if entry.get("topic"):
        context_lines.append(f"Focus topic: {entry['topic']}")
    if entry.get("source_title") or entry.get("creator"):
        context_lines.append(
            f"Reference credit: {entry.get('source_title') or 'Untitled'}"
            + (f" / {entry['creator']}" if entry.get("creator") else "")
        )
    if entry.get("seed_note"):
        context_lines.append(f"Author study cue: {entry['seed_note']}")

    ctx_block = ("\n".join(context_lines) + "\n\n") if context_lines else ""
    pull_keys = ", ".join(sorted(PULL_MECHANISMS.keys()))
    rel_keys = ", ".join(CUT_RELATIONS)
    return (
        "Watch this video WITH SOUND ON. Study both picture and audio together (dialogue cadence, breath/pauses, "
        "music beats, SFX transients, J-cuts, and L-cuts).\n\n"
        f"{ctx_block}"
        "For the key editorial choice(s) demonstrated or discussed in this video:\n"
        "1. Give each choice a descriptive kebab-case slug `id` derived from the technique (never generic ids like `choice-1`) and state the exact editor's choice in concrete visual + audio terms (no vague adjectives like 'clean', 'cinematic', 'seamless').\n"
        "2. Run the removal test: what specifically breaks if you remove that choice?\n"
        "3. Explain why it works (perceptual, rhythmic, acoustic, or narrative mechanism).\n"
        "4. State when to skip it (explicit boundary condition where using this move hurts the edit).\n"
        "5. Explain how to spot the same problem in a completely different edit (observable timeline/audio/script tell).\n"
        f"6. Compare BOTH SIDES of each studied cut (before_cut visual/audio/state -> cut_point.relation from [{rel_keys}] -> "
        f"after_cut visual/audio/state) and identify what pulls you into the next shot (pull_mechanism from [{pull_keys}]).\n"
        "7. Cite real MM:SS timestamps observed in the video. If you cannot access or hear the video, set "
        "source_accessible=false and explain honestly in access_note without fabricating observations."
    )


def _extract_interaction_text(data: dict[str, Any]) -> str:
    parts: list[str] = []
    for step in data.get("steps", []) or []:
        if step.get("type") != "model_output":
            continue
        for blk in step.get("content", []) or []:
            if isinstance(blk, dict) and blk.get("type") == "text" and blk.get("text"):
                parts.append(str(blk["text"]))
    if not parts:
        for blk in data.get("outputs", []) or []:
            if isinstance(blk, dict) and blk.get("text"):
                parts.append(str(blk["text"]))
    return "".join(parts).strip()


def _parse_json_response(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return json.loads(cleaned)


def _post_gemini_interaction(
    payload: dict[str, Any],
    *,
    api_key: str,
    timeout: int = 240,
    poll_background: bool = False,
) -> tuple[dict[str, Any], float]:
    """POST to Gemini v1beta/interactions (with optional background polling for agentic/long video)."""
    req = urllib.request.Request(
        _INTERACTIONS_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
            "Api-Revision": _API_REVISION,
        },
        method="POST",
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if poll_background:
        run_id = str(data.get("id") or "")
        status = str(data.get("status") or "").lower()
        deadline = time.monotonic() + max(60.0, float(timeout))
        interval = 3.0
        while status in ("queued", "in_progress") and run_id and time.monotonic() < deadline:
            time.sleep(interval)
            poll_req = urllib.request.Request(
                f"{_INTERACTIONS_URL}/{run_id}",
                headers={"x-goog-api-key": api_key, "Api-Revision": _API_REVISION},
                method="GET",
            )
            with urllib.request.urlopen(poll_req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            status = str(data.get("status") or "").lower()
            interval = min(10.0, interval * 1.25)
        if status in ("failed", "cancelled"):
            err = data.get("error") or status
            raise RuntimeError(f"Gemini video study interaction {status}: {err}")
    return data, round(time.perf_counter() - t0, 2)


def build_gemini_video_payload(
    media_uri: str,
    prompt: str,
    *,
    model: str = DEFAULT_GEMINI_MODEL,
    mime_type: str | None = None,
    processing: str = "default",
    fps: float | None = None,
    start_offset: str | None = None,
    end_offset: str | None = None,
    resolution: str | None = None,
) -> tuple[dict[str, Any], bool]:
    """Construct the Interactions API request payload with video BEFORE text and sound-on settings."""
    video_part: dict[str, Any] = {"type": "video", "uri": media_uri}
    if mime_type:
        video_part["mime_type"] = mime_type
    if resolution:
        if resolution not in ("low", "medium", "high"):
            raise ValueError(f"Unsupported video resolution '{resolution}'; choose low, medium, or high.")
        video_part["resolution"] = resolution

    use_background = False
    if processing == "agentic":
        video_part["processing"] = "agentic"
        use_background = True
    elif processing == "static" or any(x is not None for x in (fps, start_offset, end_offset)):
        proc_obj: dict[str, Any] = {"type": "static", "content_layers": ["frames", "audio"]}
        if fps is not None:
            if not (0.0 < float(fps) <= 24.0):
                raise ValueError(f"fps must be in (0, 24], got {fps}")
            proc_obj["fps"] = float(fps)
        if start_offset is not None:
            proc_obj["start_offset"] = _normalize_timestamp_offset(start_offset)
        if end_offset is not None:
            proc_obj["end_offset"] = _normalize_timestamp_offset(end_offset)
        video_part["processing"] = proc_obj
    elif processing != "default":
        raise ValueError(f"Unsupported processing mode '{processing}'; choose default, static, or agentic.")

    # Place video part BEFORE text prompt per Gemini Video Understanding guide.
    payload: dict[str, Any] = {
        "model": model,
        "input": [
            video_part,
            {"type": "text", "text": prompt},
        ],
        "response_format": {
            "type": "text",
            "mime_type": "application/json",
            "schema": _GEMINI_STUDY_SCHEMA,
        },
    }
    if use_background:
        payload["background"] = True
    else:
        payload["store"] = False
    return payload, use_background


def study_source_gemini(
    entry: dict[str, Any],
    validated: dict[str, Any],
    *,
    api_key: str,
    model: str = DEFAULT_GEMINI_MODEL,
    guiding_question: str = "",
    processing: str = "default",
    fps: float | None = None,
    start_offset: str | None = None,
    end_offset: str | None = None,
    resolution: str | None = None,
    timeout: int = 240,
) -> dict[str, Any]:
    """Watch one YouTube URL or local video with sound on via Gemini 4 and dissect its editorial choices."""
    src_kind = validated["source_kind"]
    media_uri = validated["normalized_source"]
    mime_type: str | None = None

    try:
        if src_kind == "local_video":
            import dstack_media

            media_uri, mime_type = dstack_media._rest_upload_gemini_file(
                Path(validated["normalized_source"]),
                api_key=api_key,
                timeout=timeout,
            )
        elif src_kind == "gemini_file":
            mime_type = "video/mp4"

        eff_start = start_offset or entry.get("start_offset") or validated.get("start_offset_hint")
        eff_end = end_offset or entry.get("end_offset")
        prompt = _build_gemini_study_prompt(entry, guiding_question=guiding_question)
        payload, use_bg = build_gemini_video_payload(
            media_uri,
            prompt,
            model=model,
            mime_type=mime_type,
            processing=processing,
            fps=fps,
            start_offset=eff_start,
            end_offset=eff_end,
            resolution=resolution,
        )
        raw_resp, elapsed = _post_gemini_interaction(
            payload,
            api_key=api_key,
            timeout=timeout,
            poll_background=use_bg,
        )
        text = _extract_interaction_text(raw_resp)
        parsed = _parse_json_response(text)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:350]
        code = "unreachable_or_private" if exc.code in (400, 403, 404) else "api_http_error"
        return {
            "ok": False,
            "status": "flagged",
            "reason_code": code,
            "reason": f"Gemini HTTP {exc.code} while opening '{validated['normalized_source']}': {body}",
        }
    except (urllib.error.URLError, TimeoutError) as exc:
        return {
            "ok": False,
            "status": "flagged",
            "reason_code": "network_or_timeout",
            "reason": f"Network/timeout error studying '{validated['normalized_source']}': {exc}",
        }
    except (ValueError, RuntimeError, json.JSONDecodeError, OSError) as exc:
        return {
            "ok": False,
            "status": "flagged",
            "reason_code": "study_failed",
            "reason": f"Could not analyze '{validated['normalized_source']}': {exc}",
        }

    if not parsed.get("source_accessible", True):
        return {
            "ok": False,
            "status": "flagged",
            "reason_code": "unreachable_or_private",
            "reason": str(parsed.get("access_note") or "Model reported source video could not be opened."),
        }

    sound_profile = parsed.get("sound_profile") or {}
    normalized_choices: list[dict[str, Any]] = []
    for idx, ch in enumerate(parsed.get("choices") or [], start=1):
        if not isinstance(ch, dict):
            continue
        seams = []
        for seam in ch.get("cut_seams") or []:
            if not isinstance(seam, dict):
                continue
            pull_raw = _slugify(str(seam.get("pull_mechanism") or "motion-match"), "motion-match")
            pull = pull_raw if pull_raw in PULL_MECHANISMS else "motion-match"
            rel_raw = _slugify(str((seam.get("cut_point") or {}).get("relation") or "hard-cut"), "hard-cut")
            relation = rel_raw if rel_raw in CUT_RELATIONS else "hard-cut"
            seams.append(
                {
                    "timestamp": str(seam.get("timestamp") or "00:00"),
                    "before_cut": {
                        "visual": str((seam.get("before_cut") or {}).get("visual") or ""),
                        "audio": str((seam.get("before_cut") or {}).get("audio") or ""),
                        "narrative_state": str((seam.get("before_cut") or {}).get("narrative_state") or ""),
                    },
                    "cut_point": {
                        "relation": relation,
                        "audio_offset_ms": (seam.get("cut_point") or {}).get("audio_offset_ms"),
                    },
                    "after_cut": {
                        "visual": str((seam.get("after_cut") or {}).get("visual") or ""),
                        "audio": str((seam.get("after_cut") or {}).get("audio") or ""),
                        "narrative_state": str((seam.get("after_cut") or {}).get("narrative_state") or ""),
                    },
                    "pull_mechanism": pull,
                    "what_pulls_you_in": str(seam.get("what_pulls_you_in") or ""),
                }
            )
        title_str = str(ch.get("title") or entry.get("topic") or f"Editorial Choice {idx}").strip()
        raw_cid = str(ch.get("id") or "").strip()
        choice_id = (
            _slugify(title_str, f"choice-{idx:02d}")
            if (not raw_cid or _GENERIC_CHOICE_ID_RE.match(raw_cid))
            else _slugify(raw_cid, _slugify(title_str, f"choice-{idx:02d}"))
        )
        normalized_choices.append(
            {
                "id": choice_id,
                "title": title_str,
                "category": _slugify(str(ch.get("category") or "pacing-and-story"), "pacing-and-story"),
                "source_ref": {
                    "title": entry.get("source_title") or title_str,
                    "creator": entry.get("creator") or "",
                    "source": validated["normalized_source"],
                    "timestamps": [str(ts) for ts in (ch.get("timestamps") or [])],
                    "provenance": "watched_with_sound" if sound_profile.get("audio_heard", True) else "watched_muted",
                },
                "editors_choice": str(ch.get("editors_choice") or "").strip(),
                "what_breaks_if_removed": str(ch.get("what_breaks_if_removed") or "").strip(),
                "why_it_works": str(ch.get("why_it_works") or "").strip(),
                "when_to_skip": str(ch.get("when_to_skip") or "").strip(),
                "how_to_spot": str(ch.get("how_to_spot") or "").strip(),
                "sound_cues": str(ch.get("sound_cues") or "").strip(),
                "cut_seams": seams,
                "dstack_checks": ["edit-audit", "script-rehearse", "video-qa", "listen-room"],
            }
        )

    return {
        "ok": True,
        "status": "studied",
        "sound_profile": sound_profile,
        "choices": normalized_choices,
        "receipt": {
            "provider": "gemini-developer-api",
            "model": model,
            "processing": processing,
            "elapsed_sec": elapsed,
            "usage": raw_resp.get("usage"),
        },
    }


def _choice_from_local_probe(entry: dict[str, Any], validated: dict[str, Any], probe: dict[str, Any]) -> dict[str, Any]:
    """Turn deterministic FFmpeg local A/V seam telemetry into a structured study choice."""
    stem = Path(validated["normalized_source"]).stem
    title = entry.get("topic") or entry.get("source_title") or f"Local Cut-Seam Study: {stem}"
    seams = probe.get("cut_seams") or []
    pull_counts = Counter(s["pull_mechanism"] for s in seams)
    top_pull = pull_counts.most_common(1)[0][0] if pull_counts else "motion-match"
    n_cuts = len(probe.get("visual_cuts") or [])
    n_pauses = len(probe.get("pauses") or [])
    has_audio = probe.get("has_audio")
    choice_text = (
        entry.get("seed_note")
        or f"Measured {n_cuts} visual cut(s) and {n_pauses} pause valley(s) across {probe.get('duration_sec', 0):.2f}s "
        f"(dominant cut pull: {top_pull})."
    )
    return {
        "id": _slugify(title, f"local-{_slugify(stem)}"),
        "title": title,
        "category": "local-av-study",
        "source_ref": {
            "title": entry.get("source_title") or stem,
            "creator": entry.get("creator") or "",
            "source": validated["normalized_source"],
            "timestamps": [s["timestamp"] for s in seams[:8]],
            "provenance": "local_av_probed",
        },
        "editors_choice": choice_text,
        "what_breaks_if_removed": (
            f"Removing the {top_pull} relationship across these {n_cuts} cut(s) disconnects picture splices from "
            "the audio/motion pull that guides viewer attention across boundaries."
        ),
        "why_it_works": PULL_MECHANISMS.get(top_pull, "Audio and motion continuity carry viewer focus across splices."),
        "when_to_skip": "Skip when a deliberate jarring jump cut or cold hard stop is required to signal rupture.",
        "how_to_spot": (
            "Run `dstack_cli.py edit-audit <clip.mp4>` or scrub with sound on in `listen-room` to inspect signed "
            "audio_offset_ms around each visual splice."
        ),
        "sound_cues": (
            f"Audio stream detected ({len(probe.get('audio_onsets_sec') or [])} onset transients, {n_pauses} pauses >= 220ms)."
            if has_audio
            else "No audio track detected in local file—attach sound before locking cut timing."
        ),
        "cut_seams": seams[:12],
        "dstack_checks": ["edit-audit", "video-qa", "motion-pair", "listen-room"],
    }


def _choice_from_seed_note(entry: dict[str, Any], *, provenance: str = "note_seeded_unwatched") -> dict[str, Any]:
    """Preserve an author's craft note honestly when a link was flagged or offline (never pretending it was watched)."""
    topic = entry.get("topic") or entry.get("source_title") or f"Study Note {entry.get('slot', 1):02d}"
    note = entry.get("seed_note") or ""
    # Heuristic pull classification from the author's craft note
    low = f"{topic} {note}".lower()
    if any(k in low for k in ("beat", "music", "tempo", "early")):
        pull = "beat-anticipation"
    elif any(k in low for k in ("joke", "punchline", "break", "steady pace")):
        pull = "rhythm-break"
    elif any(k in low for k in ("pause", "silence", "meaning")):
        pull = "meaning-pause"
    elif any(k in low for k in ("need", "feature", "loud", "voice", "problem")):
        pull = "causal-need"
    elif any(k in low for k in ("sound lead", "j-cut", "audio lead")):
        pull = "sound-lead-j-cut"
    elif any(k in low for k in ("object", "same object", "angle", "skip repeated")):
        pull = "object-anchor"
    else:
        pull = "motion-match"

    return {
        "id": _slugify(f"{entry.get('slot', 0):02d}-{topic}" if entry.get("slot") else topic),
        "title": topic[:1].upper() + topic[1:] if topic else "Editorial Note",
        "category": "pacing-and-story",
        "source_ref": {
            "title": entry.get("source_title") or topic,
            "creator": entry.get("creator") or "",
            "source": entry.get("raw_source") or "",
            "timestamps": [],
            "provenance": provenance,
        },
        "editors_choice": note or f"Study {topic} with sound on once a valid video URL is supplied.",
        "what_breaks_if_removed": (
            f"Without applying '{topic}', transitions lose their {pull} continuity and force the viewer to re-orient manually."
        ),
        "why_it_works": PULL_MECHANISMS.get(pull, "Connects both sides of the cut with clear perceptual pull."),
        "when_to_skip": "Supply the full accessible video URL and run with `--backend gemini` to refine exact skip conditions from the source.",
        "how_to_spot": "Audit the rough cut on mute and with sound on via `edit-audit` / `script-rehearse` to catch missing pull across cuts.",
        "sound_cues": "Unverified until video is watched with sound on (`--backend gemini` with full URL or local video file).",
        "cut_seams": [
            {
                "timestamp": "unwatched-note",
                "before_cut": {
                    "visual": "Outgoing beat establishes expectation or physical anchor.",
                    "audio": "Listen for cadence, beat pickup, or spoken setup.",
                    "narrative_state": f"Setup before '{topic}'.",
                },
                "cut_point": {"relation": "unwatched-seed", "audio_offset_ms": None},
                "after_cut": {
                    "visual": "Incoming beat answers or completes the pull.",
                    "audio": "Verify audio lead/carry with sound on.",
                    "narrative_state": f"Resolution of '{topic}'.",
                },
                "pull_mechanism": pull,
                "what_pulls_you_in": note or PULL_MECHANISMS[pull],
            }
        ],
        "dstack_checks": ["edit-audit", "script-rehearse", "video-qa"],
    }


# ---------------------------------------------------------------------------
# Reusable Editing Skill Compiler (Passes scripts/skill_audit.py!)
# ---------------------------------------------------------------------------


def _truncate_words(text: str, limit: int) -> str:
    clean = " ".join(str(text or "").replace("|", "/").split())
    if len(clean) <= limit:
        return clean
    cut = clean[: max(1, limit - 1)].rsplit(" ", 1)[0].rstrip(" ,;:-—")
    return (cut or clean[: max(1, limit - 1)]) + "…"


def _build_skill_markdown(
    playbook: dict[str, Any],
    *,
    skill_name: str,
    skill_title: str,
) -> str:
    """Compile a lean (<10 KB), actionable reusable editing SKILL.md for the user's next project."""
    choices = playbook.get("choices") or []
    flagged = playbook.get("flagged_sources") or []
    question = playbook.get("guiding_question") or "When do you cut, pause, or let a beat land?"
    desc = (
        f"Reusable video editing, pacing, and cut-seam craft skill ({skill_title}). "
        "Use when planning shot transitions, cutting narrative/launch videos, pacing visual essays, "
        "or auditing cut seams and audio leads in a new project. "
        "Do not use for static UI styling, print posters, or backend code changes."
    )

    lines: list[str] = [
        "---",
        f"name: {skill_name}",
        f"description: '{desc.replace(chr(39), '')}'",
        "metadata:",
        "    author: dstack-edit-study",
        "    version: 1.0.0",
        "---",
        "",
        f"# {skill_title}",
        "",
        f"**Guiding question:** {question}",
        "",
        "Watch every rough cut twice—once **with sound on** for cadence, beat anticipation, pauses, and J/L audio leads, and once **on mute** to test whether visual anchors hold across each splice. Detailed cut-seam anatomy lives in [Cut-Seam Ledger](references/cut-seams.md).",
        "",
        "## Editorial Choices Matrix",
        "",
        "| Choice | Core Move | Cut-Seam Pull | When to Skip |",
        "|---|---|---|---|",
    ]
    for ch in choices[:16]:
        seams = ch.get("cut_seams") or []
        pull = seams[0]["pull_mechanism"] if seams else "motion-match"
        move = _truncate_words(str(ch.get("editors_choice") or ""), 110)
        skip = _truncate_words(str(ch.get("when_to_skip") or ""), 92)
        title = str(ch.get("title") or ch.get("id") or "Choice").replace("|", "/")
        lines.append(f"| **{title}** | {move} | `{pull}` | {skip} |")

    lines.extend(["", "## Cut-Seam & Removal Rules", ""])
    # Keep SKILL.md comfortably below 10 KB budget while packing high-signal actionable rules.
    for idx, ch in enumerate(choices[:12], start=1):
        src = ch.get("source_ref") or {}
        credit = f"{src.get('title', '')} / {src.get('creator', '')}".strip(" /")
        prov = src.get("provenance") or "studied"
        seams = ch.get("cut_seams") or []
        pull_txt = seams[0].get("what_pulls_you_in", "") if seams else ""
        lines.append(f"### {idx:02d}. {ch.get('title', ch.get('id', 'Choice'))}")
        if credit:
            lines.append(f"- **Source:** {credit} (`{prov}`)")
        lines.append(f"- **Choice:** {ch.get('editors_choice', '')}")
        lines.append(f"- **What breaks if removed:** {ch.get('what_breaks_if_removed', '')}")
        lines.append(f"- **Why it works:** {ch.get('why_it_works', '')}")
        lines.append(f"- **When to skip:** {ch.get('when_to_skip', '')}")
        lines.append(f"- **Spot it in another edit:** {ch.get('how_to_spot', '')}")
        if pull_txt:
            lines.append(f"- **Across the cut:** {pull_txt}")
        lines.append("")

    if flagged:
        lines.extend(
            [
                "## Flagged Reference Links (Re-check Before Treating as Watched)",
                "",
            ]
        )
        for fl in flagged[:10]:
            lines.append(
                f"- `{fl.get('raw_source') or '(empty)'}` ({fl.get('topic') or 'untitled'}): "
                f"**{fl.get('reason_code')}** — {fl.get('reason')}"
            )
        lines.append("")

    lines.extend(
        [
            "## Next-Project Verification Loop",
            "",
            "1. Rehearse copy and beat order before rendering frames (`script-rehearse <project>/script.srt`).",
            "2. Run `edit-audit <project>/script.srt` (or `<project>/edit.json` / `<project>/cut.mp4`) against this skill's `references/editing-playbook.json` to catch zero-pause meaning pivots, uncarried gaps, flat pacing, and late audio seams.",
            "3. Inspect cut pairs frame-by-frame in `motion-pair` and audition audio lead/pauses in `listen-room` before final `video-qa`.",
            "",
        ]
    )

    body = "\n".join(lines)
    # Guarantee SKILL.md stays under the 10 KB budget (detailed entries always live in references/cut-seams.md).
    if len(body.encode("utf-8")) > 9600:
        compact = [
            "---",
            f"name: {skill_name}",
            f"description: '{desc.replace(chr(39), '')}'",
            "metadata:",
            "    author: dstack-edit-study",
            "    version: 1.0.0",
            "---",
            "",
            f"# {skill_title}",
            "",
            f"**Guiding question:** {question}",
            "",
            "Full cut-seam breakdowns, removal proofs, skip conditions, and diagnostic triggers live in [Cut-Seam Ledger](references/cut-seams.md).",
            "",
            "| Choice | Pull Mechanism | Spot It In Another Edit |",
            "|---|---|---|",
        ]
        for ch in choices:
            seams = ch.get("cut_seams") or []
            pull = seams[0]["pull_mechanism"] if seams else "motion-match"
            spot = _truncate_words(str(ch.get("how_to_spot") or ""), 115)
            compact.append(f"| **{str(ch.get('title', '')).replace('|', '/')}** | `{pull}` | {spot} |")
        compact.extend(
            [
                "",
                "## Next-Project Workflow",
                "",
                "Run `edit-audit` on `<project>/script.srt`, `<project>/edit.json`, or `<project>/master.mp4` with this skill's playbook (`references/editing-playbook.json`), then verify cut seams with `motion-pair` and sound-on timing with `listen-room`.",
                "",
            ]
        )
        body = "\n".join(compact)
    return body


def _render_choice_seam_section(idx: int, ch: dict[str, Any]) -> str:
    """Render one studied choice and its before/after cut-seam tables as Markdown."""
    src = ch.get("source_ref") or {}
    lines: list[str] = [f"### {idx:02d}. {ch.get('title', ch.get('id', 'Choice'))}", ""]
    credit = f"{src.get('title', '')} / {src.get('creator', '')}".strip(" /")
    if credit:
        lines.append(f"- **Reference:** {credit} (`{src.get('provenance', 'studied')}`)")
    if src.get("timestamps"):
        lines.append(f"- **Timestamps:** {', '.join(src['timestamps'])}")
    lines.append(f"- **Editor's choice:** {ch.get('editors_choice', '')}")
    lines.append(f"- **What breaks if removed:** {ch.get('what_breaks_if_removed', '')}")
    lines.append(f"- **Why it works:** {ch.get('why_it_works', '')}")
    lines.append(f"- **When to skip:** {ch.get('when_to_skip', '')}")
    lines.append(f"- **How to spot in another edit:** {ch.get('how_to_spot', '')}")
    if ch.get("sound_cues"):
        lines.append(f"- **Sound cues:** {ch['sound_cues']}")
    lines.append("")
    for seam in ch.get("cut_seams") or []:
        bc = seam.get("before_cut") or {}
        cp = seam.get("cut_point") or {}
        ac = seam.get("after_cut") or {}
        offset = cp.get("audio_offset_ms")
        off_txt = f" ({offset:+d}ms audio)" if isinstance(offset, int) else ""
        lines.extend(
            [
                "| Side | Visual | Audio | Narrative State |",
                "|---|---|---|---|",
                f"| **Before cut** | {str(bc.get('visual', '')).replace('|', '/')} | {str(bc.get('audio', '')).replace('|', '/')} | {str(bc.get('narrative_state', '')).replace('|', '/')} |",
                f"| **After cut** | {str(ac.get('visual', '')).replace('|', '/')} | {str(ac.get('audio', '')).replace('|', '/')} | {str(ac.get('narrative_state', '')).replace('|', '/')} |",
                "",
                f"- **Cut point:** `{cp.get('relation', 'hard-cut')}`{off_txt} · **Pull mechanism:** `{seam.get('pull_mechanism', 'motion-match')}`",
                f"- **What pulls you into the next shot:** {seam.get('what_pulls_you_in', '')}",
                "",
            ]
        )
    return "\n".join(lines)


def _build_cut_seams_docs(
    playbook: dict[str, Any],
    *,
    skill_title: str,
    max_doc_bytes: int = 22000,
) -> dict[str, str]:
    """Build references/cut-seams.md (auto-sharding into cut-seams-NN.md if > 22 KB to obey 25 KB doc budget)."""
    question = playbook.get("guiding_question") or "When do you cut, pause, or let a beat land?"
    choices = playbook.get("choices") or []
    flagged = playbook.get("flagged_sources") or []

    header = (
        f"# {skill_title} — Cut-Seam Ledger & Diagnostic Playbook\n\n"
        f"Guiding question: **{question}**\n\n"
        "## Both Sides of Each Cut\n\n"
    )
    sections = [_render_choice_seam_section(idx, ch) for idx, ch in enumerate(choices, start=1)]
    flagged_md = ""
    if flagged:
        f_lines = ["## Flagged / Unopened Links", ""]
        for fl in flagged:
            f_lines.append(
                f"- Slot {fl.get('slot', '?')} (`{fl.get('raw_source') or '(none)'}`): "
                f"`{fl.get('reason_code')}` — {fl.get('reason')}"
            )
        f_lines.append("")
        flagged_md = "\n".join(f_lines)

    single = header + "\n".join(sections) + ("\n" + flagged_md if flagged_md else "")
    if len(single.encode("utf-8")) <= max_doc_bytes or len(sections) <= 1:
        return {"cut-seams.md": single}

    # Partition sections cleanly into <max_doc_bytes shard files linked from cut-seams.md
    shards: list[list[tuple[int, str, str]]] = []
    cur_shard: list[tuple[int, str, str]] = []
    cur_bytes = 512
    for idx, (ch, sec) in enumerate(zip(choices, sections), start=1):
        sec_bytes = len(sec.encode("utf-8")) + 2
        if cur_shard and cur_bytes + sec_bytes > max_doc_bytes:
            shards.append(cur_shard)
            cur_shard = []
            cur_bytes = 512
        cur_shard.append((idx, str(ch.get("title") or ch.get("id") or f"Choice {idx}"), sec))
        cur_bytes += sec_bytes
    if cur_shard:
        shards.append(cur_shard)

    docs: dict[str, str] = {}
    index_lines = [
        f"# {skill_title} — Cut-Seam Ledger Index",
        "",
        f"Guiding question: **{question}**",
        "",
        "Each part stays within the 25 KB document budget and details both sides of every studied cut:",
        "",
    ]
    for s_idx, group in enumerate(shards, start=1):
        fname = f"cut-seams-{s_idx:02d}.md"
        first_i, last_i = group[0][0], group[-1][0]
        titles = "; ".join(t for _, t, _ in group)
        index_lines.append(
            f"- [Part {s_idx:02d} (Choices {first_i:02d}–{last_i:02d})]({fname}) — {_truncate_words(titles, 140)}"
        )
        shard_header = (
            f"# {skill_title} — Cut-Seam Ledger (Part {s_idx:02d})\n\n"
            "Back to [Cut-Seam Ledger Index](cut-seams.md).\n\n"
            "## Both Sides of Each Cut\n\n"
        )
        docs[fname] = shard_header + "\n".join(sec for _, _, sec in group)

    index_lines.append("")
    if flagged_md:
        index_lines.append(flagged_md)
    docs["cut-seams.md"] = "\n".join(index_lines)
    return docs


def emit_editing_skill(
    playbook: dict[str, Any],
    skill_dir: str | Path,
    *,
    skill_name: str | None = None,
    skill_title: str | None = None,
) -> dict[str, Any]:
    """Compile a studied playbook into a standalone, skill_audit-clean reusable editing skill directory."""
    dest = Path(skill_dir).resolve()
    refs_dir = dest / "references"
    refs_dir.mkdir(parents=True, exist_ok=True)

    resolved_name = _slugify(skill_name or dest.name, "editing-craft")
    resolved_title = skill_title or playbook.get("title") or resolved_name.replace("-", " ").title()

    skill_md = _build_skill_markdown(playbook, skill_name=resolved_name, skill_title=resolved_title)
    seam_docs = _build_cut_seams_docs(playbook, skill_title=resolved_title)
    skill_toml = (
        "# Generated by dstack edit-study. Audited by scripts/skill_audit.py.\n\n"
        "[skill]\n"
        f'name = "{resolved_name}"\n'
        f"summary = {json.dumps(f'Editing choices from {resolved_title}, with the seam of each cut.', ensure_ascii=False)}\n\n"
        "[dependencies]\n"
        "requires = []\n"
        "optional = []\n\n"
        "[budget]\n"
        "skill_md_kb = 10\n"
        "doc_kb = 25\n\n"
        "[files.tool_loaded]\n"
        '"references/editing-playbook.json" = "Structured dstack.edit-study/v1 playbook consumed by dstack_cli.py edit-audit and edit-study --merge"\n'
    )

    # Remove stale cut-seams-*.md shards from earlier runs so zero orphan docs remain
    for old_shard in refs_dir.glob("cut-seams-*.md"):
        old_shard.unlink()

    skill_md_path = dest / "SKILL.md"
    skill_toml_path = dest / "skill.toml"
    playbook_path = refs_dir / "editing-playbook.json"

    skill_md_path.write_text(skill_md, encoding="utf-8")
    skill_toml_path.write_text(skill_toml, encoding="utf-8")
    written_seam_paths: list[str] = []
    for fname, content in seam_docs.items():
        fp = refs_dir / fname
        fp.write_text(content, encoding="utf-8")
        written_seam_paths.append(str(fp))
    playbook_path.write_text(json.dumps(playbook, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return {
        "skill_dir": str(dest),
        "skill_name": resolved_name,
        "skill_title": resolved_title,
        "skill_md": str(skill_md_path),
        "skill_md_bytes": len(skill_md.encode("utf-8")),
        "skill_toml": str(skill_toml_path),
        "cut_seams_md": str(refs_dir / "cut-seams.md"),
        "cut_seam_docs": written_seam_paths,
        "playbook_json": str(playbook_path),
    }


# ---------------------------------------------------------------------------
# Offline Zero-CDN Cut-Seam Study Room HTML
# ---------------------------------------------------------------------------


def render_edit_study_room(
    playbook: dict[str, Any],
    out_html: str | Path,
    *,
    skill_markdown: str | None = None,
    title: str | None = None,
) -> dict[str, Any]:
    """Generate a zero-CDN, accessible offline HTML Cut-Seam & Editing Craft Study Room."""
    out_path = Path(out_html).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    room_title = title or f"Cut-Seam Study Room · {playbook.get('title') or 'Editing Craft'}"
    compiled_md = skill_markdown or _build_skill_markdown(
        playbook,
        skill_name=_slugify(playbook.get("title") or "editing-craft"),
        skill_title=playbook.get("title") or "Editing Craft",
    )
    payload = {
        "title": room_title,
        "guiding_question": playbook.get("guiding_question") or "When do you cut, pause, or let a beat land?",
        "choices": playbook.get("choices") or [],
        "flagged_sources": playbook.get("flagged_sources") or [],
        "pull_mechanisms": PULL_MECHANISMS,
        "skill_md": compiled_md,
        "playbook": playbook,
    }
    choices = payload["choices"]
    flagged = payload["flagged_sources"]

    html_doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(room_title)}</title>
<style>
:root {{
  --bg: #111316;
  --surface: #181c21;
  --surface-2: #20262e;
  --border: #2c3440;
  --ink: #f2f4f8;
  --ink-muted: #9aa5b4;
  --accent: #e59a3c;
  --accent-ink: #111316;
  --ok: #5bc28c;
  --warn: #e9b44c;
  --danger: #e46c6c;
  --mono: ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
  --sans: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  color-scheme: only dark;
  accent-color: var(--accent);
}}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; padding: 0; background: var(--bg); color: var(--ink); font-family: var(--sans); line-height: 1.5; }}
.skip-link {{
  position: fixed; left: 12px; top: 8px; background: var(--accent); color: var(--accent-ink);
  padding: 10px 14px; min-block-size: 44px; min-inline-size: 44px; border-radius: 6px;
  font-weight: 600; text-decoration: none; z-index: 999; display: inline-flex; align-items: center;
}}
.skip-link:not(:focus):not(:focus-visible):not(:active) {{ clip-path: inset(50%); pointer-events: none; opacity: 0; }}
.visually-hidden {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }}
header.topbar {{
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
  padding: 14px 20px; border-bottom: 1px solid var(--border); background: var(--surface);
}}
header.topbar h1 {{ margin: 0; font-size: 1.08rem; font-weight: 650; letter-spacing: -0.01em; }}
.question {{ margin: 4px 0 0; font-size: 0.9rem; color: var(--ink-muted); }}
.meta-row {{ display: flex; flex-wrap: wrap; gap: 8px; font-family: var(--mono); font-size: 0.76rem; }}
.pill {{
  display: inline-flex; align-items: center; padding: 3px 9px; border-radius: 999px;
  border: 1px solid var(--border); background: var(--surface-2); color: var(--ink);
}}
.pill-warn {{ border-color: rgba(233, 180, 76, 0.55); color: var(--warn); }}
.pill-ok {{ border-color: rgba(91, 194, 140, 0.5); color: var(--ok); }}
.toolbar {{
  display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
  padding: 10px 20px; border-bottom: 1px solid var(--border); background: var(--surface);
}}
button {{
  font: inherit; color: var(--ink); background: var(--surface-2); border: 1px solid var(--border);
  border-radius: 6px; padding: 6px 12px; min-block-size: 38px; cursor: pointer; font-size: 0.84rem;
}}
button:hover {{ border-color: var(--accent); }}
button[aria-pressed="true"] {{ background: var(--accent); color: var(--accent-ink); border-color: var(--accent); font-weight: 600; }}
:where(button, a, summary):focus-visible {{ outline: 2px solid var(--accent); outline-offset: 2px; }}
main {{ max-width: 1280px; margin: 0 auto; padding: 20px; display: flex; flex-direction: column; gap: 20px; }}
.flagged-banner {{
  border: 1px solid rgba(233, 180, 76, 0.45); background: rgba(233, 180, 76, 0.08);
  border-radius: 10px; padding: 14px 16px;
}}
.flagged-banner h2 {{ margin: 0 0 8px; font-size: 0.94rem; color: var(--warn); }}
.flagged-list {{ margin: 0; padding-left: 18px; font-size: 0.86rem; color: var(--ink-muted); }}
.flagged-list code {{ color: var(--ink); font-family: var(--mono); }}
.cards {{ display: flex; flex-direction: column; gap: 18px; }}
.choice-card {{
  background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 18px;
  display: flex; flex-direction: column; gap: 14px;
}}
.choice-head {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 10px; }}
.choice-head h2 {{ margin: 0; font-size: 1.08rem; }}
.credit {{ font-family: var(--mono); font-size: 0.76rem; color: var(--ink-muted); }}
.choice-lead {{ margin: 0; font-size: 0.96rem; max-width: 72ch; }}
.seam-triptych {{
  display: grid; grid-template-columns: minmax(0, 1fr) minmax(170px, 0.55fr) minmax(0, 1fr);
  gap: 10px; align-items: stretch;
}}
@media (max-width: 820px) {{ .seam-triptych {{ grid-template-columns: 1fr; }} }}
.seam-box {{
  background: var(--bg); border: 1px solid var(--border); border-radius: 8px; padding: 12px;
  font-size: 0.85rem;
}}
.seam-box h3 {{
  margin: 0 0 6px; font-family: var(--mono); font-size: 0.75rem; text-transform: uppercase;
  letter-spacing: 0.06em; color: var(--ink-muted);
}}
.seam-pull {{
  border-color: rgba(229, 154, 60, 0.55); background: rgba(229, 154, 60, 0.08);
  display: flex; flex-direction: column; justify-content: center; gap: 6px;
}}
.pull-tag {{
  display: inline-block; align-self: flex-start; font-family: var(--mono); font-size: 0.75rem;
  padding: 2px 8px; border-radius: 999px; background: var(--accent); color: var(--accent-ink); font-weight: 600;
}}
.rubric-grid {{
  display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px;
}}
@media (max-width: 760px) {{ .rubric-grid {{ grid-template-columns: 1fr; }} }}
.rubric-cell {{
  background: var(--surface-2); border-radius: 8px; padding: 12px; font-size: 0.86rem;
}}
.rubric-cell strong {{
  display: block; font-family: var(--mono); font-size: 0.75rem; text-transform: uppercase;
  letter-spacing: 0.05em; color: var(--accent); margin-bottom: 4px;
}}
.rubric-cell.ablation strong {{ color: var(--danger); }}
@media (max-width: 640px), (pointer: coarse) {{ button, .skip-link {{ min-block-size: 44px; min-inline-size: 44px; }} }}
@media (prefers-reduced-motion: reduce) {{ *, *::before, *::after {{ transition-duration: 0.001ms !important; }} }}
</style>
</head>
<body>
<a href="#main-study" class="skip-link">Skip to editing study</a>
<header class="topbar">
  <div>
    <h1>{html.escape(room_title)}</h1>
    <p class="question">{html.escape(payload["guiding_question"])}</p>
  </div>
  <div class="meta-row">
    <span class="pill pill-ok">{len(choices)} choices</span>
    <span class="pill {"pill-warn" if flagged else "pill-ok"}">{len(flagged)} flagged links</span>
  </div>
</header>

<div class="toolbar" role="toolbar" aria-label="Study room filters and exports">
  <button type="button" class="filter-btn" data-pull="all" aria-pressed="true">All pulls</button>
  <span id="pull-filters" style="display:contents"></span>
  <button type="button" id="btn-copy-skill">Copy SKILL.md</button>
  <button type="button" id="btn-copy-json">Copy Playbook JSON</button>
</div>

<main id="main-study" tabindex="-1">
  <div id="live-status" class="visually-hidden" aria-live="polite"></div>
  <section id="flagged-section" class="flagged-banner" aria-label="Flagged reference links" {"hidden" if not flagged else ""}>
    <h2>Flagged / Unopened Links ({len(flagged)})</h2>
    <ul class="flagged-list" id="flagged-list"></ul>
  </section>
  <section class="cards" id="choices-grid" aria-label="Studied editorial choices"></section>
</main>

<script type="application/json" id="study-data">{_safe_json_script(payload)}</script>
<script>
(function () {{
  const DATA = JSON.parse(document.getElementById('study-data').textContent);
  const grid = document.getElementById('choices-grid');
  const flaggedList = document.getElementById('flagged-list');
  const pullSlot = document.getElementById('pull-filters');
  const statusEl = document.getElementById('live-status');
  let activePull = 'all';

  function announce(msg) {{ statusEl.textContent = msg; }}

  function el(tag, attrs, text) {{
    const node = document.createElement(tag);
    if (attrs) Object.entries(attrs).forEach(([k, v]) => node.setAttribute(k, v));
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }}

  (DATA.flagged_sources || []).forEach((fl) => {{
    const li = document.createElement('li');
    li.appendChild(el('code', null, fl.raw_source || '(missing)'));
    li.appendChild(document.createTextNode(' — ' + (fl.topic ? fl.topic + ': ' : '') + fl.reason_code + ' (' + fl.reason + ')'));
    flaggedList.appendChild(li);
  }});

  const usedPulls = Array.from(new Set(
    (DATA.choices || []).flatMap((c) => (c.cut_seams || []).map((s) => s.pull_mechanism)).filter(Boolean)
  ));
  usedPulls.forEach((p) => {{
    const btn = el('button', {{ type: 'button', class: 'filter-btn', 'data-pull': p, 'aria-pressed': 'false' }}, p);
    pullSlot.appendChild(btn);
  }});

  function render() {{
    grid.replaceChildren();
    const list = (DATA.choices || []).filter((c) => {{
      if (activePull === 'all') return true;
      return (c.cut_seams || []).some((s) => s.pull_mechanism === activePull);
    }});
    list.forEach((ch, idx) => {{
      const card = el('article', {{ class: 'choice-card' }});
      const head = el('div', {{ class: 'choice-head' }});
      head.appendChild(el('h2', null, String(idx + 1).padStart(2, '0') + ' / ' + (ch.title || ch.id)));
      const src = ch.source_ref || {{}};
      const creditParts = [src.title, src.creator, src.provenance].filter(Boolean);
      head.appendChild(el('span', {{ class: 'credit' }}, creditParts.join(' · ')));
      card.appendChild(head);
      card.appendChild(el('p', {{ class: 'choice-lead' }}, ch.editors_choice || ''));

      const seam = (ch.cut_seams || [])[0];
      if (seam) {{
        const trip = el('div', {{ class: 'seam-triptych' }});
        const bBox = el('div', {{ class: 'seam-box' }});
        bBox.appendChild(el('h3', null, 'Before Cut'));
        bBox.appendChild(el('p', null, 'Visual: ' + ((seam.before_cut || {{}}).visual || '')));
        bBox.appendChild(el('p', null, 'Audio: ' + ((seam.before_cut || {{}}).audio || '')));

        const pBox = el('div', {{ class: 'seam-box seam-pull' }});
        pBox.appendChild(el('span', {{ class: 'pull-tag' }}, seam.pull_mechanism || 'cut'));
        const cp = seam.cut_point || {{}};
        const off = typeof cp.audio_offset_ms === 'number' ? ' (' + (cp.audio_offset_ms >= 0 ? '+' : '') + cp.audio_offset_ms + 'ms)' : '';
        pBox.appendChild(el('div', {{ class: 'credit' }}, (cp.relation || 'cut') + off));
        pBox.appendChild(el('p', null, seam.what_pulls_you_in || ''));

        const aBox = el('div', {{ class: 'seam-box' }});
        aBox.appendChild(el('h3', null, 'After Cut'));
        aBox.appendChild(el('p', null, 'Visual: ' + ((seam.after_cut || {{}}).visual || '')));
        aBox.appendChild(el('p', null, 'Audio: ' + ((seam.after_cut || {{}}).audio || '')));

        trip.append(bBox, pBox, aBox);
        card.appendChild(trip);
      }}

      const rubric = el('div', {{ class: 'rubric-grid' }});
      [
        ['What Breaks If Removed', ch.what_breaks_if_removed, 'ablation'],
        ['Why It Works', ch.why_it_works, ''],
        ['When to Skip It', ch.when_to_skip, ''],
        ['How to Spot in Another Edit', ch.how_to_spot, ''],
      ].forEach(([label, val, extra]) => {{
        const cell = el('div', {{ class: ('rubric-cell ' + extra).trim() }});
        cell.appendChild(el('strong', null, label));
        cell.appendChild(el('span', null, val || '—'));
        rubric.appendChild(cell);
      }});
      card.appendChild(rubric);
      grid.appendChild(card);
    }});
    announce('Showing ' + list.length + ' editorial choice(s).');
  }}

  document.querySelector('.toolbar').addEventListener('click', (e) => {{
    const btn = e.target.closest('.filter-btn');
    if (!btn) return;
    activePull = btn.getAttribute('data-pull');
    document.querySelectorAll('.filter-btn').forEach((b) => b.setAttribute('aria-pressed', String(b === btn)));
    render();
  }});

  async function copyText(txt, label) {{
    try {{
      await navigator.clipboard.writeText(txt);
      announce(label + ' copied to clipboard.');
    }} catch {{
      announce('Clipboard unavailable; inspect #study-data JSON.');
    }}
  }}
  document.getElementById('btn-copy-skill').addEventListener('click', () => copyText(DATA.skill_md, 'SKILL.md'));
  document.getElementById('btn-copy-json').addEventListener('click', () => copyText(JSON.stringify(DATA.playbook, null, 2), 'Playbook JSON'));

  render();
}})();
</script>
</body>
</html>
"""
    out_path.write_text(html_doc, encoding="utf-8")
    return {"ok": True, "room_html": str(out_path), "bytes": len(html_doc.encode("utf-8"))}


# ---------------------------------------------------------------------------
# Main Orchestrator: run_edit_study
# ---------------------------------------------------------------------------


def run_edit_study(
    inputs: Sequence[str | Path] = (),
    *,
    inline_text: str | None = None,
    seed: str | None = None,
    merge_playbooks: Sequence[str | Path] = (),
    backend: str = "local",
    model: str = DEFAULT_GEMINI_MODEL,
    processing: str = "default",
    fps: float | None = None,
    start_offset: str | None = None,
    end_offset: str | None = None,
    resolution: str | None = None,
    keep_flagged_notes: bool = False,
    title: str | None = None,
    guiding_question: str | None = None,
    out_playbook: str | Path | None = None,
    emit_skill_dir: str | Path | None = None,
    skill_name: str | None = None,
    out_room: str | Path | None = None,
    workers: int = 1,
    timeout: int = 240,
) -> dict[str, Any]:
    """Study reference videos/links with sound on, flag broken links, and compile a reusable editing skill."""
    if backend not in ("local", "gemini", "auto"):
        raise ValueError(f"Unsupported backend '{backend}'; choose local, gemini, or auto.")
    api_key = _resolve_gemini_api_key()
    effective_backend = "gemini" if (backend == "gemini" or (backend == "auto" and api_key)) else "local"
    if effective_backend == "gemini" and not api_key:
        raise ValueError("Live sound-on video study (--backend gemini) requires GEMINI_API_KEY.")

    parsed = parse_study_sources(inputs, inline_text=inline_text)
    study_title = title or parsed["title"]
    study_question = guiding_question or parsed["guiding_question"]

    choices: list[dict[str, Any]] = []
    flagged_sources: list[dict[str, Any]] = []
    pending_live_sources: list[dict[str, Any]] = []
    source_reports: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []

    # 1. Load optional built-in seed canon
    if seed:
        key = seed.strip().lower()
        if key not in BUILT_IN_SEEDS:
            raise ValueError(f"Unknown seed '{seed}'; choose from {sorted(BUILT_IN_SEEDS)}.")
        canon = copy.deepcopy(BUILT_IN_SEEDS[key])
        study_title = study_title or canon["title"]
        study_question = study_question or canon["guiding_question"]
        choices.extend(canon["choices"])

    # 2. Merge optional prior study playbooks
    for mp in merge_playbooks:
        p = Path(mp).resolve()
        if not p.is_file():
            raise FileNotFoundError(f"Merge playbook not found: {p}")
        prev = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(prev, dict):
            raise ValueError(f"Invalid playbook JSON in {p}")
        study_title = study_title or str(prev.get("title") or "")
        study_question = study_question or str(prev.get("guiding_question") or "")
        for ch in prev.get("choices") or []:
            if isinstance(ch, dict):
                choices.append(copy.deepcopy(ch))
        for fl in prev.get("flagged_sources") or []:
            if isinstance(fl, dict):
                flagged_sources.append(copy.deepcopy(fl))

    study_title = study_title or "Editing Craft Playbook"
    study_question = study_question or "When do you cut, pause, or let a beat land?"

    # 3. Validate every source entry; flag unopenable links and keep going
    valid_entries: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for entry in parsed["sources"]:
        val = validate_source(entry)
        if not val["ok"]:
            flagged_item = {
                "slot": entry["slot"],
                "topic": entry.get("topic") or "",
                "source_title": entry.get("source_title") or "",
                "creator": entry.get("creator") or "",
                "raw_source": entry.get("raw_source") or "",
                "reason_code": val["reason_code"],
                "reason": val["reason"],
                "seed_note": entry.get("seed_note") or "",
            }
            flagged_sources.append(flagged_item)
            source_reports.append({**flagged_item, "status": "flagged"})
            if keep_flagged_notes and entry.get("seed_note"):
                choices.append(_choice_from_seed_note(entry, provenance="note_seeded_unwatched"))
            continue
        valid_entries.append((entry, val))

    # 4. Process valid sources (sound-on live Gemini OR deterministic offline local probing)
    if effective_backend == "gemini" and valid_entries:
        max_w = max(1, min(4, int(workers)))
        ordered_results: dict[int, dict[str, Any]] = {}

        def _work(idx: int, pair: tuple[dict[str, Any], dict[str, Any]]) -> tuple[int, dict[str, Any]]:
            ent, val = pair
            res = study_source_gemini(
                ent,
                val,
                api_key=api_key,
                model=model,
                guiding_question=study_question,
                processing=processing,
                fps=fps,
                start_offset=start_offset,
                end_offset=end_offset,
                resolution=resolution,
                timeout=timeout,
            )
            return idx, res

        if max_w == 1 or len(valid_entries) == 1:
            for idx, pair in enumerate(valid_entries):
                _, res = _work(idx, pair)
                ordered_results[idx] = res
        else:
            with ThreadPoolExecutor(max_workers=max_w) as pool:
                futs = [pool.submit(_work, idx, pair) for idx, pair in enumerate(valid_entries)]
                for fut in as_completed(futs):
                    idx, res = fut.result()
                    ordered_results[idx] = res

        for idx, (entry, val) in enumerate(valid_entries):
            res = ordered_results[idx]
            if not res["ok"]:
                flagged_item = {
                    "slot": entry["slot"],
                    "topic": entry.get("topic") or "",
                    "source_title": entry.get("source_title") or "",
                    "creator": entry.get("creator") or "",
                    "raw_source": val["normalized_source"],
                    "reason_code": res["reason_code"],
                    "reason": res["reason"],
                    "seed_note": entry.get("seed_note") or "",
                }
                flagged_sources.append(flagged_item)
                source_reports.append({**flagged_item, "status": "flagged"})
                if keep_flagged_notes and entry.get("seed_note"):
                    choices.append(_choice_from_seed_note(entry, provenance="note_seeded_unwatched"))
            else:
                choices.extend(res["choices"])
                if res.get("receipt"):
                    receipts.append({"slot": entry["slot"], "source": val["normalized_source"], **res["receipt"]})
                source_reports.append(
                    {
                        "slot": entry["slot"],
                        "topic": entry.get("topic") or "",
                        "raw_source": val["normalized_source"],
                        "status": "studied_with_sound",
                        "choices_extracted": len(res["choices"]),
                        "sound_profile": res.get("sound_profile"),
                    }
                )
    else:
        for entry, val in valid_entries:
            if val["source_kind"] == "local_video":
                probe = analyze_local_video_seams(val["normalized_source"])
                if probe["ok"]:
                    if probe.get("has_audio") is False:
                        flagged_sources.append(
                            {
                                "slot": entry["slot"],
                                "topic": entry.get("topic") or "",
                                "source_title": entry.get("source_title") or "",
                                "creator": entry.get("creator") or "",
                                "raw_source": val["normalized_source"],
                                "reason_code": "no_audio_track",
                                "reason": "Local video has no audio stream; sound-on checks require an audio track.",
                                "seed_note": entry.get("seed_note") or "",
                            }
                        )
                    choices.append(_choice_from_local_probe(entry, val, probe))
                    source_reports.append(
                        {
                            "slot": entry["slot"],
                            "raw_source": val["normalized_source"],
                            "status": "local_av_probed",
                            "visual_cuts": len(probe["visual_cuts"]),
                            "has_audio": probe["has_audio"],
                        }
                    )
                else:
                    flagged_item = {
                        "slot": entry["slot"],
                        "topic": entry.get("topic") or "",
                        "raw_source": val["normalized_source"],
                        "reason_code": "ffmpeg_missing",
                        "reason": probe.get("note") or "FFmpeg not installed for local video probing.",
                        "seed_note": entry.get("seed_note") or "",
                    }
                    flagged_sources.append(flagged_item)
                    source_reports.append({**flagged_item, "status": "flagged"})
                    if keep_flagged_notes and entry.get("seed_note"):
                        choices.append(_choice_from_seed_note(entry, provenance="note_seeded_unwatched"))
            else:
                # Valid YouTube URL or Gemini file URI in offline local mode -> queue honestly, never fabricate!
                pending = {
                    "slot": entry["slot"],
                    "topic": entry.get("topic") or "",
                    "source_title": entry.get("source_title") or "",
                    "creator": entry.get("creator") or "",
                    "normalized_source": val["normalized_source"],
                    "reason": "Offline --backend local does not fetch remote URLs; re-run with --backend gemini to watch with sound on.",
                    "seed_note": entry.get("seed_note") or "",
                }
                pending_live_sources.append(pending)
                source_reports.append({**pending, "status": "pending_live_watch"})
                if keep_flagged_notes and entry.get("seed_note"):
                    choices.append(_choice_from_seed_note(entry, provenance="note_seeded_unwatched"))

    # Deduplicate choices only when both slug and source match; disambiguate collisions across distinct sources.
    dedup_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    used_ids: dict[str, str] = {}
    for ch in choices:
        raw_id = str(ch.get("id") or "")
        title_fallback = str(ch.get("title") or "choice")
        base_id = (
            _slugify(title_fallback, "choice")
            if (not raw_id.strip() or _GENERIC_CHOICE_ID_RE.match(raw_id.strip()))
            else _slugify(raw_id, _slugify(title_fallback, "choice"))
        )
        src_key = str((ch.get("source_ref") or {}).get("source") or "")
        pair = (base_id, src_key)
        if pair in dedup_by_key:
            ch["id"] = dedup_by_key[pair]["id"]
            dedup_by_key[pair] = ch
            continue
        cid = base_id
        suffix = 2
        while cid in used_ids and used_ids[cid] != src_key:
            cid = f"{base_id[:58]}-{suffix}"
            suffix += 1
        ch["id"] = cid
        used_ids[cid] = src_key
        dedup_by_key[pair] = ch
    final_choices = list(dedup_by_key.values())

    # Lint compiled choice prose for anti-slop hygiene (informational telemetry)
    prose_blob = "\n".join(
        f"{c.get('editors_choice', '')} {c.get('what_breaks_if_removed', '')} {c.get('why_it_works', '')}"
        for c in final_choices
    )
    # Playbook prose states craft rules, not observations of one image, so no evidence is required of it.
    critique_lint = lint_critique(prose_blob, unslop=True, require_evidence=False)

    pull_dist = dict(
        Counter(
            seam.get("pull_mechanism", "motion-match") for c in final_choices for seam in (c.get("cut_seams") or [])
        )
    )

    playbook: dict[str, Any] = {
        "schema": SCHEMA_VERSION,
        "generated_at": datetime.now(UTC).isoformat(),
        "title": study_title,
        "guiding_question": study_question,
        "backend": effective_backend,
        "model": model if effective_backend == "gemini" else None,
        "sound_on_required": True,
        "choice_count": len(final_choices),
        "flagged_count": len(flagged_sources),
        "pending_live_count": len(pending_live_sources),
        "pull_distribution": pull_dist,
        "choices": final_choices,
        "flagged_sources": flagged_sources,
        "pending_live_sources": pending_live_sources,
        "source_reports": source_reports,
        "receipts": receipts,
        "critique_hygiene": {
            "ok": critique_lint.get("ok", True),
            "violation_count": len(critique_lint["violations"]) + len(critique_lint["unslop_violations"]),
        },
    }

    if out_playbook is not None:
        op = Path(out_playbook).resolve()
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(json.dumps(playbook, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    emitted_skill: dict[str, Any] | None = None
    compiled_skill_md: str | None = None
    if emit_skill_dir is not None:
        emitted_skill = emit_editing_skill(
            playbook,
            emit_skill_dir,
            skill_name=skill_name,
            skill_title=study_title,
        )
        compiled_skill_md = Path(emitted_skill["skill_md"]).read_text(encoding="utf-8")

    room_info: dict[str, Any] | None = None
    if out_room is not None:
        room_info = render_edit_study_room(
            playbook,
            out_room,
            skill_markdown=compiled_skill_md,
            title=f"Cut-Seam Study · {study_title}",
        )

    return {
        "ok": True,
        "schema": SCHEMA_VERSION,
        "title": study_title,
        "guiding_question": study_question,
        "backend": effective_backend,
        "sources_total": len(parsed["sources"]),
        "choice_count": len(final_choices),
        "flagged_count": len(flagged_sources),
        "pending_live_count": len(pending_live_sources),
        "pull_distribution": pull_dist,
        "flagged_sources": flagged_sources,
        "pending_live_sources": pending_live_sources,
        "out_playbook": str(Path(out_playbook).resolve()) if out_playbook else None,
        "emitted_skill": emitted_skill,
        "study_room": room_info,
        "choices": final_choices,
        "receipts": receipts,
    }


# ---------------------------------------------------------------------------
# Next-Project Deterministic Editorial Audit (`edit-audit`)
# ---------------------------------------------------------------------------


def _load_playbook_index(playbook_path: str | Path | None) -> tuple[dict[str, dict[str, Any]], str]:
    if playbook_path is None:
        choices = PACING_AND_STORY_CANON["choices"]
        return {c["id"]: c for c in choices}, "builtin:pacing-and-story"
    p = Path(playbook_path).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Editing playbook not found: {p}")
    data = json.loads(p.read_text(encoding="utf-8"))
    raw_choices = data.get("choices") if isinstance(data, dict) else data
    if not isinstance(raw_choices, list):
        raise ValueError(f"Editing playbook must contain a 'choices' list: {p}")
    idx = {str(c.get("id") or f"choice-{i}"): c for i, c in enumerate(raw_choices, start=1) if isinstance(c, dict)}
    return idx, str(p)


def _lookup_choice(index: dict[str, dict[str, Any]], choice_id: str) -> dict[str, Any]:
    if choice_id in index:
        return index[choice_id]
    # Fallback to built-in canon so custom playbooks still produce actionable advice
    for c in PACING_AND_STORY_CANON["choices"]:
        if c["id"] == choice_id:
            return c
    return {}


def edit_audit(
    target_path: str | Path,
    *,
    playbook_path: str | Path | None = None,
    fps: float = 60.0,
    strict: bool = False,
) -> dict[str, Any]:
    """Audit a next-project .srt script, edit.json beat map, or .mp4/.webm rough cut against an editing playbook."""
    p = Path(target_path).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Edit audit target not found: {p}")

    playbook_idx, playbook_src = _load_playbook_index(playbook_path)
    ext = p.suffix.lower()
    findings: list[dict[str, Any]] = []

    def _add(
        *,
        rule: str,
        severity: str,
        choice_id: str,
        timestamp_sec: float,
        message: str,
        fix_hint: str,
        evidence: dict[str, Any] | None = None,
    ) -> None:
        ref = _lookup_choice(playbook_idx, choice_id)
        findings.append(
            {
                "rule": rule,
                "severity": severity,
                "choice_id": choice_id,
                "choice_title": ref.get("title") or choice_id,
                "timestamp_sec": round(timestamp_sec, 3),
                "message": message,
                "fix_hint": fix_hint,
                "what_breaks_if_removed": ref.get("what_breaks_if_removed", ""),
                "when_to_skip": ref.get("when_to_skip", ""),
                "evidence": evidence or {},
            }
        )

    if ext in (".srt", ".json"):
        plan = load_edit_plan(p, fps=fps)
        cues = plan["cues"]

        # 1. Zero-pause meaning pivots & uncarried long pauses (Choice 04 / 03)
        for i, cue in enumerate(cues):
            line = str(cue.get("line") or "").strip()
            gap = float(cue.get("gap_before_sec") or 0.0)
            words = int(cue.get("words") or 0)
            first_word = re.sub(r"^[^a-zA-Z]+", "", line.split()[0]).lower() if line.split() else ""
            prev_words = int(cues[i - 1].get("words") or 0) if i > 0 else 0

            is_pivot = i > 0 and (first_word in _PIVOT_STARTS or (prev_words >= 10 and 1 <= words <= 5))
            if is_pivot and gap < 0.18:
                _add(
                    rule="zero-pause-turn",
                    severity="warning",
                    choice_id="04-when-to-leave-a-pause",
                    timestamp_sec=float(cue["start_sec"]),
                    message=(
                        f"Cue {cue['index']} ('{line[:56]}') hits a narrative pivot/punchline with only "
                        f"{int(round(gap * 1000))}ms gap after cue {cues[i - 1]['index']}."
                    ),
                    fix_hint=(
                        "Audition a 250–500ms breath of live room tone before this line; keep the pause if cutting "
                        "it flattens the turn or changes what the line means."
                    ),
                    evidence={
                        "cue_index": cue["index"],
                        "gap_before_sec": gap,
                        "first_word": first_word,
                        "words": words,
                    },
                )

            if gap >= 2.5 and i > 0 and not str(cue.get("carry") or "").strip():
                _add(
                    rule="uncarried-long-gap",
                    severity="warning",
                    choice_id="04-when-to-leave-a-pause",
                    timestamp_sec=float(cue["start_sec"]) - gap,
                    message=f"{gap:.2f}s silent gap before cue {cue['index']} has no declared visual carry.",
                    fix_hint=(
                        "Run Tommy DeWitt's cut-then-restore test: tighten the gap first, and only restore it if "
                        "visual action or emotional meaning requires the hold."
                    ),
                    evidence={"before_cue": cue["index"], "gap_sec": gap},
                )

            # 2. Rushed beats (over-compressed copy)
            if float(cue.get("wpm") or 0.0) > 210.0 or (words >= 3 and float(cue.get("duration_sec") or 0.0) < 0.70):
                _add(
                    rule="rushed-beat",
                    severity="error",
                    choice_id="01-compressing-an-action",
                    timestamp_sec=float(cue["start_sec"]),
                    message=(
                        f"Cue {cue['index']} runs at {cue['wpm']} WPM ({words} words in {cue['duration_sec']:.2f}s)—"
                        "too fast for clean visual+spoken comprehension."
                    ),
                    fix_hint="Trim filler words or extend the hold so the picture and line breathe cleanly.",
                    evidence={"cue_index": cue["index"], "wpm": cue["wpm"], "duration_sec": cue["duration_sec"]},
                )

        # 3. Flat monotonous cadence run (Choice 03: steady pace needs a deliberate break)
        spoken = [c for c in cues if int(c.get("words") or 0) > 0 and float(c.get("duration_sec") or 0.0) > 0.2]
        if len(spoken) >= 4:
            run_flagged = False
            for start in range(0, len(spoken) - 3):
                win = spoken[start : start + 4]
                durs = [float(c["duration_sec"]) for c in win]
                mean_d = statistics.mean(durs)
                cv = (statistics.pstdev(durs) / mean_d) if mean_d > 0 else 1.0
                wpms = [float(c["wpm"]) for c in win]
                wpm_spread = max(wpms) - min(wpms)
                if cv < 0.16 and wpm_spread < 24.0 and not run_flagged:
                    _add(
                        rule="flat-cadence-run",
                        severity="warning",
                        choice_id="03-landing-a-joke",
                        timestamp_sec=float(win[0]["start_sec"]),
                        message=(
                            f"Cues {win[0]['index']}–{win[-1]['index']} hold near-identical timing "
                            f"(duration CV={cv:.2f}, WPM spread={wpm_spread:.1f}) with no rhythm break."
                        ),
                        fix_hint=(
                            "Use the steady cadence as setup, then break it with a shorter punch beat, reaction cut, "
                            "or deliberate pause on the turn."
                        ),
                        evidence={
                            "start_cue": win[0]["index"],
                            "end_cue": win[-1]["index"],
                            "duration_cv": round(cv, 3),
                        },
                    )
                    run_flagged = True

        # 4. Missing cut-seam pull/carry on structured edit.json beat maps (Choices 01 & 05)
        if plan["source_kind"] == "json":
            raw_json = json.loads(p.read_text(encoding="utf-8"))
            raw_list = (
                raw_json.get("beats") or raw_json.get("cues") or raw_json.get("lines") or raw_json.get("events") or []
                if isinstance(raw_json, dict)
                else raw_json
            )
            missing_pull_indices = []
            for idx, item in enumerate(raw_list, start=1):
                if not isinstance(item, dict):
                    continue
                has_handoff = any(
                    str(item.get(k) or "").strip() for k in ("carry", "pull", "pull_mechanism", "setup_for", "answers")
                )
                if idx > 1 and not has_handoff:
                    missing_pull_indices.append(idx)
            if missing_pull_indices:
                first_idx = missing_pull_indices[0]
                ts = float(cues[min(first_idx - 1, len(cues) - 1)]["start_sec"])
                _add(
                    rule="missing-cut-pull",
                    severity="warning",
                    choice_id="05-setting-up-the-next-feature",
                    timestamp_sec=ts,
                    message=(
                        f"{len(missing_pull_indices)} cut transition(s) in {p.name} lack a declared `carry`, "
                        "`pull`, or `setup_for` bridge between outgoing and incoming beats."
                    ),
                    fix_hint=(
                        "Compare both sides of each cut and declare what pulls the viewer forward "
                        "(e.g., object-anchor, motion-match, sound-lead-j-cut, or causal-need)."
                    ),
                    evidence={"missing_beat_indices": missing_pull_indices},
                )

        err_count = sum(1 for f in findings if f["severity"] == "error")
        warn_count = sum(1 for f in findings if f["severity"] == "warning")
        ok = (err_count == 0) and (not strict or warn_count == 0)
        return {
            "ok": ok,
            "target": str(p),
            "target_kind": plan["source_kind"],
            "playbook": playbook_src,
            "cue_count": plan["cue_count"],
            "median_wpm": plan["median_wpm"],
            "carry_coverage": plan["carry_coverage"],
            "error_count": err_count,
            "warning_count": warn_count,
            "findings": findings,
        }

    if ext in VIDEO_EXTENSIONS:
        probe = analyze_local_video_seams(p)
        if not probe["ok"]:
            raise RuntimeError(probe.get("note") or f"Could not probe video {p}")
        if not probe["has_audio"]:
            _add(
                rule="no-audio-track",
                severity="error",
                choice_id="02-cutting-on-the-beat",
                timestamp_sec=0.0,
                message="Video has no audio stream; sound-on pacing, J-cuts, pauses, and beat hits cannot be verified.",
                fix_hint="Mux narration/music/SFX before auditing editorial timing.",
            )

        # Check cut-seam timing & static holds
        for seam in probe["cut_seams"]:
            cp = seam["cut_point"]
            off = cp.get("audio_offset_ms")
            if cp["relation"] == "hard-cut" and probe["has_audio"]:
                _add(
                    rule="unanchored-hard-cut",
                    severity="warning",
                    choice_id="02-cutting-on-the-beat",
                    timestamp_sec=float(seam["timestamp_sec"]),
                    message=f"Visual cut at {seam['timestamp']} has no audio transient or pause pull within ±800ms.",
                    fix_hint="Verify visual object/motion anchor across the cut or introduce a 150–350ms J-cut sound lead.",
                    evidence={"timestamp": seam["timestamp"]},
                )
            elif isinstance(off, int) and 140 <= off <= 450:
                _add(
                    rule="post-cut-beat-lag",
                    severity="warning",
                    choice_id="02-cutting-on-the-beat",
                    timestamp_sec=float(seam["timestamp_sec"]),
                    message=f"Cut at {seam['timestamp']} enters {off}ms before the audio transient (verify intentional anticipation vs. drift).",
                    fix_hint="Check in `motion-pair` / `listen-room` that the incoming visual action peaks squarely on the beat.",
                    evidence={"audio_offset_ms": off},
                )

        shots = probe["shot_durations_sec"]
        if len(shots) >= 4:
            for start in range(0, len(shots) - 3):
                win = shots[start : start + 4]
                mean_s = statistics.mean(win)
                cv = (statistics.pstdev(win) / mean_s) if mean_s > 0 else 1.0
                if cv < 0.14:
                    _add(
                        rule="monotonous-shot-cadence",
                        severity="warning",
                        choice_id="03-landing-a-joke",
                        timestamp_sec=round(sum(shots[:start]), 3),
                        message=f"4 consecutive shots hold nearly identical lengths ({win}, CV={cv:.2f}).",
                        fix_hint="Break the metronomic cadence on the reveal/punchline beat unless hypnotic repetition is intended.",
                        evidence={"shot_durations_sec": win, "cv": round(cv, 3)},
                    )
                    break

        err_count = sum(1 for f in findings if f["severity"] == "error")
        warn_count = sum(1 for f in findings if f["severity"] == "warning")
        ok = (err_count == 0) and (not strict or warn_count == 0)
        return {
            "ok": ok,
            "target": str(p),
            "target_kind": "video",
            "playbook": playbook_src,
            "duration_sec": probe["duration_sec"],
            "has_audio": probe["has_audio"],
            "visual_cut_count": len(probe["visual_cuts"]),
            "pause_count": len(probe["pauses"]),
            "cut_seams": probe["cut_seams"],
            "error_count": err_count,
            "warning_count": warn_count,
            "findings": findings,
        }

    raise ValueError(
        f"Unsupported edit-audit target '{p.name}'. Supply an .srt subtitle script, edit.json beat map, or video file."
    )
