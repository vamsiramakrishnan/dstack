"""Ways to make a picture: what each one can say, and the words that make an image model do it.

An image model has no lens and no shutter. In a test with one scene, "200mm, f/2" and "1/2 second" changed little,
and saying what they do to the picture changed everything. So ``say`` describes the result. ``rig`` names the real
setup, for the person who reads it and for a real camera. ``exemplars/09_kit.jpg`` shows one scene in all of them.
"""

from __future__ import annotations

from typing import NamedTuple


class Way(NamedTuple):
    rig: str
    good_for: str
    say: str
    tool: str = ""


PLAIN = "plain"

KIT: dict[str, Way] = {
    PLAIN: Way("35mm at eye level", "When what happens is enough. Needs a reason like every other way", ""),
    "across-the-street": Way(
        "200mm, f/2.8, through leaves close to the lens",
        "Something private that we were not meant to see",
        "We stand far away across the road and look through a hedge that almost touches the lens: big soft shapes "
        "without detail cover the edges and part of the person. The buildings behind look stacked, close and large. "
        "Nobody knows that we are there.",
    ),
    "world-rushes-by": Way(
        "Tripod, 1/2 second, dark filter",
        "Somebody whose time has stopped, or who does not notice the rest",
        "The camera stands still for half a second. The person stands still too, and is sharp. Everybody who walks "
        "past has turned into long soft streaks of color without faces or outlines. One of them passes right in "
        "front of us and covers a quarter of the frame.",
        "expose",
    ),
    "swing-along": Way(
        "85mm, 1/15 second, turning with the subject",
        "Hurry, escape, being carried away",
        "The person moves fast from left to right and the camera swings along. The face is nearly sharp, the legs are "
        "blurred, and the whole background has become horizontal stripes of color.",
    ),
    "from-the-ground": Way(
        "14mm, camera on the floor",
        "Being small, or somebody who feels enormous today",
        "The camera lies on the ground a hand's width from the shoes. The shoes are huge at the bottom of the frame, "
        "the person rises steeply above them, the face is small at the top, and the walls lean in.",
    ),
    "straight-down": Way(
        "35mm on an overhead arm or a balcony",
        "A pattern, a gap in it, or a life laid out",
        "We look straight down from above. Whatever lies or stands there becomes a flat pattern with its shadows, and there "
        "is no horizon. The thing that matters is well off the center.",
    ),
    "two-places-in-one": Way(
        "50mm at a window, without a polarizer",
        "Somebody who is here and somewhere else",
        "We look through a window from outside. The person is behind the glass, and the street behind us is reflected "
        "in the same glass, so that both places lie on top of each other and part of the face is lost in the "
        "reflection.",
    ),
    "against-the-light": Way(
        "Exposed for the window, not for the face",
        "Not knowing who, or not wanting to be read",
        "The light is all behind. The person is one dark shape with no visible features, and only the outline of hair "
        "and hands tells what they are doing.",
    ),
    "near-and-far": Way(
        "Split diopter, or two frames focused apart",
        "Two things that weigh the same: an object here, a person there",
        "One thing right in front of our eyes fills the left half of the frame, so near that it looks huge, and it is "
        "perfectly sharp. What we look at is far away in the right half, just as sharp. A soft seam runs between them.",
    ),
    "one-detail": Way(
        "100mm macro, a few centimeters away",
        "The whole story in one small sign",
        "We are a few centimeters away from one small detail, and it fills the frame. We can see the threads, the "
        "pores or the scratches. Everything else is gone in blur, and there is no whole person in the picture.",
    ),
    "caught-by-flash": Way(
        "Small camera with the flash on it, at night",
        "Being caught, a party, too much truth",
        "The flash on the camera hits from the front: flat hard light, a hard shadow right behind, shiny skin, and "
        "black night a few steps further back. The frame is tilted, and somebody is cut off by the edge.",
    ),
    "one-small-light": Way(
        "f/1.2, ISO 6400, no lamp of our own",
        "What is only said in the dark",
        "The only light comes from one small thing in the scene, such as the screen of a phone. It lights a cheek and "
        "two fingers. Nearly everything else in the frame is dark, and a little rough.",
    ),
    "tiny-in-it": Way(
        "Drone or roof, everything sharp",
        "A feeling that is larger, or smaller, than the place",
        "We are very far away and high up. The place fills the frame and everything in it is sharp. The person is as "
        "small as a fingernail, and we find them only because of one color.",
    ),
    "twice-on-one-film": Way(
        "Two exposures on one frame",
        "Now and then, or two people who think of each other",
        "Two pictures lie on one frame: a large, pale profile of the person, and inside its darker parts a second, "
        "smaller scene. Where one is bright, the other disappears.",
        "sandwich",
    ),
    "frames-in-a-row": Way(
        "Motor drive, one spot, six frames",
        "What lies in the change, not in one moment",
        "A strip of six small pictures in two rows, taken from one spot a second apart. The framing stays the same, "
        "and only a small thing changes from each one to the next. The last one is nearly empty.",
        "omni",
    ),
    "cut-out": Way(
        "A print, scissors, plain paper",
        "Somebody who is missing",
        "An ordinary snapshot printed on paper. One person has been cut out of it with scissors, so that a clean white "
        "hole in the exact shape of that person is left. Everybody else is still there and still looks the same.",
        "matte",
    ),
    "finished-and-sketched": Way(
        "Oil on raw canvas",
        "What matters and what does not, or theirs and yours",
        "A painting on raw canvas. One thing is painted with complete care, down to its highlights. All the rest is a "
        "few quick charcoal lines on bare canvas.",
    ),
    "two-inks": Way(
        "Linocut in two colors",
        "One plain fact, with nothing to hide behind",
        "A linocut in black and one other color, on cream paper. Large flat shapes with cut marks, no gray and no "
        "gradients. The second color is used for one thing only.",
    ),
}


def kit() -> dict[str, str]:
    """What each way is good for. The words for the model are added by ``shoot --shot``."""
    return {
        name: f"{way.good_for}. ({way.rig}{f'; or build it with {way.tool}' if way.tool else ''})"
        for name, way in KIT.items()
    }
