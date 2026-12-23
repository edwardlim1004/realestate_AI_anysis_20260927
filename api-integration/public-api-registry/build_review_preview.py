"""Package the existing review screen beside the workflow JSON for offline viewing."""

import json
import os
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
ADVANCED = ROOT / "bossauction-lab" / "advanced"
REVIEW = ADVANCED / "review"


def build(snapshot):
    html = (REVIEW / "index.html").read_text(encoding="utf-8")
    style = (REVIEW / "review.css").read_text(encoding="utf-8")
    scripts = []
    for file in (ADVANCED / "core.js", REVIEW / "official.js", REVIEW / "model.js", REVIEW / "review.js"):
        source = file.read_text(encoding="utf-8")
        source = re.sub(r"^import [^\n]+;\n", "", source, flags=re.MULTILINE)
        source = re.sub(r"^export (?=(?:const|let|function|class)\b)", "", source, flags=re.MULTILINE)
        if "</script" in source.lower():
            raise ValueError("Unexpected script closing tag in local source")
        scripts.append(source)
    encoded = json.dumps(snapshot, ensure_ascii=False).replace("<", "\\u003c")
    return (
        html.replace('<link rel="stylesheet" href="./review.css">', f"<style>\n{style}\n</style>")
        .replace('<script type="module" src="./review.js"></script>', "")
        .replace('href="../"', 'href="https://github.com/edwardlim1004/realestate_AI_anysis_20260927/pull/50"')
        .replace("</body>", '<script type="application/json" id="bundled-snapshot">' + encoded
                 + '</script>\n<script type="module">\n' + "\n".join(scripts) + "\n</script>\n</body>")
    )


if __name__ == "__main__":
    output = Path(os.environ.get("AUCTION_ARTIFACT_DIR", "auction-artifact"))
    with (output / "onbid-lots.json").open(encoding="utf-8") as source:
        (output / "bossauction-review.html").write_text(build(json.load(source)), encoding="utf-8")
    print("BossAuction 검토 화면 패키징 완료")
