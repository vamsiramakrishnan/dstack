"""One step of a build: read the request, write the image, answer with what was made."""

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

request_path, response_path = map(Path, sys.argv[1:3])
request = json.loads(request_path.read_text())
width, height = request["canvas"]["width"], request["canvas"]["height"]

poster = Image.new("RGB", (width, height), "#f4f0e8")
ImageDraw.Draw(poster).ellipse([60, 140, width - 60, height - 140], fill=request["params"]["accent"])
poster.save(Path(request["outputDir"]) / "poster.png")

response_path.write_text(
    json.dumps({"protocolVersion": 1, "artifacts": {"image": {"path": "poster.png", "mediaType": "image/png"}}})
)
