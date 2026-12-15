#!/usr/bin/env python3
"""Validate the static Vitalis Interactive website with the standard library."""

from __future__ import annotations

import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_CONTACTS = (
    "hello@vitalisinteractive.com",
    "support@vitalisinteractive.com",
)
EXPECTED_NAV = (('Home', 'index.html'), ('Games', 'games.html'), ('Studio', 'studio.html'), ('Updates', 'latest.html'), ('Support', 'support.html'), ('Contact', 'contact.html'))
CURRENT_PAGE = {'index.html': 'index.html', 'games.html': 'games.html', 'studio.html': 'studio.html', 'latest.html': 'latest.html', 'support.html': 'support.html', 'contact.html': 'contact.html'}
REQUIRED_STYLES = {"styles.css", "foundation.css"}
LEGACY_FILES = {
    "script.js",
    "site-v2.css",
    "site-v3.css",
    "site-v4.css",
    "hero-v5.css",
}
ACTIVE_DOCUMENTS = ("README.md", "DESIGN.md", "PRODUCT.md", "AGENTS.md")
OLD_PUBLIC_EMAIL = "vitalisinteractive@gmail.com"
TRACKER_URL = "https://tracker.metricool.com/resources/be.js"
TRACKER_HASH = "f0e9f7ba2d868aa7d04d28c28366f0ec"
MSO_PAGE = "main-street-operator.html"
MSO_RELEASE_PAGES = ("index.html", "games.html", MSO_PAGE)
MSO_STATUS = "Available now · Steam Early Access"
MSO_STORE_URL = "https://store.steampowered.com/app/5070740/Main_Street_Operator/"
MSO_DEMO_URL = f"{MSO_STORE_URL}#game_area_purchase"
BUNDLE_URL = "https://store.steampowered.com/bundle/92639/Vitalis_Business_Simulations/"
BUNDLE_CAPSULE = "assets/games/vitalis-business-simulations-capsule.webp"
BUNDLE_FEATURE_PAGES = ("index.html", "games.html")
BUNDLE_PRODUCT_PAGES = ("family-office-simulator.html", MSO_PAGE)


def _decode(values: tuple[int, ...]) -> str:
    return "".join(chr(value) for value in values)


def _protected_public_phrases() -> tuple[str, ...]:
    """Return restricted phrases without spelling private/reveal terms in source."""
    encoded = (
        (80, 111, 114, 116, 102, 111, 108, 105, 111, 32, 80, 108, 97, 121, 116, 104, 114, 111, 117, 103, 104),
        (84, 72, 69, 80, 79, 82, 84, 70, 79, 76, 73, 79, 80, 76, 65, 89, 84, 72, 82, 79, 85, 71, 72),
        (82, 97, 110, 99, 104, 32, 66, 111, 115, 115),
        (84, 114, 97, 105, 108, 98, 108, 97, 122, 101, 114),
    )
    return tuple(_decode(value).casefold() for value in encoded)


def _protected_identity_terms() -> set[str]:
    encoded = (
        (82, 121, 97, 110),
        (114, 121, 97, 110, 64),
    )
    terms = {_decode(value).casefold() for value in encoded}

    # The surname is intentionally not stored in this public repository. When
    # Git history is available, protect non-organizational author-name parts too.
    try:
        result = subprocess.run(
            ["git", "log", "--format=%aN"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return terms

    protected_first_name = _decode(encoded[0]).casefold()
    exclusions = {"vitalis", "interactive", "github", "actions", "noreply"}
    for name in result.stdout.splitlines():
        parts = re.findall(r"[A-Za-z][A-Za-z'-]{2,}", name)
        if protected_first_name not in {part.casefold() for part in parts}:
            continue
        for part in parts:
            folded = part.casefold()
            if folded not in exclusions:
                terms.add(folded)
    return terms


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.paths: list[tuple[str, str]] = []
        self.images: list[dict[str, str]] = []
        self.stylesheets: list[str] = []
        self.scripts: list[str] = []
        self.metadata: dict[str, str] = {}
        self.links: list[dict[str, str]] = []
        self.nav_links: list[dict[str, str]] = []
        self.footer_links: list[str] = []
        self._in_primary_nav = False
        self._in_footer = False
        self._current_link: dict[str, str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key: value or "" for key, value in attrs}
        if tag == "nav" and values.get("aria-label") == "Primary navigation":
            self._in_primary_nav = True
        elif tag == "footer":
            self._in_footer = True

        for attr in ("href", "src"):
            if values.get(attr):
                self.paths.append((attr, values[attr]))

        if tag == "img":
            self.images.append(values)
        elif tag == "link" and "stylesheet" in values.get("rel", "").split():
            self.stylesheets.append(values.get("href", ""))
        elif tag == "script" and values.get("src"):
            self.scripts.append(values["src"])
        elif tag == "meta":
            key = values.get("name") or values.get("property")
            if key:
                self.metadata[key] = values.get("content", "")
        elif tag == "a":
            self._current_link = {
                "href": values.get("href", ""),
                "current": values.get("aria-current", ""),
                "class": values.get("class", ""),
                "text": "",
            }
            if self._in_footer:
                self.footer_links.append(values.get("href", ""))

    def handle_data(self, data: str) -> None:
        if self._current_link is not None:
            self._current_link["text"] += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._current_link is not None:
            link = self._current_link
            link["text"] = " ".join(link["text"].split())
            self.links.append(link)
            if self._in_primary_nav:
                self.nav_links.append(link)
            self._current_link = None
        elif tag == "nav" and self._in_primary_nav:
            self._in_primary_nav = False
        elif tag == "footer" and self._in_footer:
            self._in_footer = False


def _internal_target(page: Path, raw_url: str) -> Path | None:
    if raw_url.startswith("//"):
        return None
    parsed = urlsplit(raw_url)
    if parsed.scheme or not parsed.path:
        return None
    path_text = unquote(parsed.path)
    if path_text == "/":
        return ROOT / "index.html"
    if path_text.startswith("/"):
        target = ROOT / path_text.lstrip("/")
    else:
        target = page.parent / path_text
    if path_text.endswith("/"):
        target /= "index.html"
    return target.resolve()


def _page_errors(page: Path, text: str, parser: PageParser) -> list[str]:
    errors: list[str] = []
    lowered = text.casefold()

    for attr, raw_url in parser.paths:
        target = _internal_target(page, raw_url)
        if target is not None and (ROOT not in target.parents and target != ROOT):
            errors.append(f"{page.name}: {attr} escapes the repository root")
        elif target is not None and not target.exists():
            errors.append(f"{page.name}: broken internal {attr} path: {raw_url}")

    for image in parser.images:
        if "alt" not in image or len(image["alt"].strip()) < 3:
            errors.append(f"{page.name}: image is missing useful alt text")

    for phrase in _protected_public_phrases():
        if phrase in lowered:
            errors.append(f"{page.name}: contains a paused or unrevealed project reference")
            break

    for term in _protected_identity_terms():
        found = term in lowered if term.endswith("@") else re.search(
            rf"(?<![A-Za-z]){re.escape(term)}(?![A-Za-z])", lowered
        )
        if found:
            errors.append(f"{page.name}: contains a protected personal identifier")
            break

    if OLD_PUBLIC_EMAIL in lowered:
        errors.append(f"{page.name}: contains the retired public email address")

    for contact in REQUIRED_CONTACTS:
        if contact not in lowered:
            errors.append(f"{page.name}: missing required public contact address")

    actual_nav = tuple((link["text"], link["href"]) for link in parser.nav_links)
    if actual_nav != EXPECTED_NAV:
        errors.append(f"{page.name}: primary navigation labels or order are inconsistent")

    expected_current = CURRENT_PAGE.get(page.name)
    current_links = [link for link in parser.nav_links if link["current"] == "page"]
    if expected_current:
        if len(current_links) != 1 or current_links[0]["href"] != expected_current:
            errors.append(f"{page.name}: aria-current does not identify the current page")
    elif current_links:
        errors.append(f"{page.name}: unexpected aria-current in primary navigation")

    if "contact.html" not in parser.footer_links:
        errors.append(f"{page.name}: footer is missing the Contact link")
    if "privacy.html" not in parser.footer_links:
        errors.append(f"{page.name}: footer is missing the Privacy link")

    styles = set(parser.stylesheets)
    if not REQUIRED_STYLES.issubset(styles):
        errors.append(f"{page.name}: missing required active styles")
    if "newsletter.css" in styles:
        errors.append(f"{page.name}: retired newsletter stylesheet remains linked")
    if 'href="dispatch.html"' in text and page.name != "dispatch.html":
        errors.append(f"{page.name}: retired newsletter is still promoted")
    if page.name == "dispatch.html" and ("sibforms.com" in text or "<iframe" in text):
        errors.append("dispatch.html: retired signup embed remains active")
    if parser.scripts.count("site.js") != 1:
        errors.append(f"{page.name}: must load site.js exactly once")

    for legacy in LEGACY_FILES:
        if legacy.casefold() in lowered:
            errors.append(f"{page.name}: references deleted legacy file {legacy}")

    return errors


def _mso_errors(page_name: str, text: str, parser: PageParser) -> list[str]:
    errors: list[str] = []
    if page_name == MSO_PAGE:
        sections = re.findall(r"<section\b[^>]*>.*?</section>", text, flags=re.DOTALL)
        feature = next((section for section in sections if 'class="vi-product-hero"' in section), "")
        release_copy = text
    else:
        cards = re.findall(r"<article\b[^>]*>.*?</article>", text, flags=re.DOTALL)
        feature = next((card for card in cards if f'href="{MSO_PAGE}"' in card), "")
        dealer_card = next((card for card in cards if 'href="dealer-principal.html"' in card), "")
        if "Free demo · Full game coming soon" not in dealer_card:
            errors.append(f"{page_name}: Dealer Principal card must retain its coming-soon status")
        release_copy = feature

    if MSO_STATUS not in feature:
        errors.append(f"{page_name}: MSO feature is missing its Steam Early Access status")
    if re.search(r"coming soon|wishlist|still in development", release_copy, flags=re.IGNORECASE):
        errors.append(f"{page_name}: outdated MSO prerelease copy")

    feature_parser = PageParser()
    feature_parser.feed(feature)
    actions = [
        (link["text"].removesuffix(" ↗"), link["href"], "vi-primary" in link["class"].split())
        for link in feature_parser.links
        if "vi-button" in link["class"].split() or "vi-inline-link" in link["class"].split()
    ]
    expected_actions = [
        ("Get it on Steam", MSO_STORE_URL, True),
        ("Play the free demo", MSO_DEMO_URL, False),
    ]
    if page_name == MSO_PAGE:
        expected_actions.append(("Get the Steam bundle", BUNDLE_URL, False))
    if actions != expected_actions:
        errors.append(f"{page_name}: MSO must show the Steam purchase first and the free demo second")

    if page_name == MSO_PAGE:
        demo_links = [
            link["href"] for link in parser.links
            if link["text"].removesuffix(" ↗") == "Play the free demo"
        ]
        if demo_links != [MSO_DEMO_URL, MSO_DEMO_URL]:
            errors.append(f"{page_name}: both MSO demo links must open the Steam download section")

    for field in ("description", "og:description", "twitter:description"):
        if "Main Street Operator in Steam Early Access" not in parser.metadata.get(field, ""):
            errors.append(f"{page_name}: {field} is missing the MSO Early Access release")

    return errors


def _bundle_errors(page_name: str, text: str, parser: PageParser) -> list[str]:
    errors: list[str] = []
    bundle_links = [link for link in parser.links if link["href"] == BUNDLE_URL]
    if len(bundle_links) != 1:
        errors.append(f"{page_name}: expected one link to the official Vitalis Steam bundle")

    if page_name in BUNDLE_PRODUCT_PAGES:
        if bundle_links and "vi-inline-link" not in bundle_links[0]["class"].split():
            errors.append(f"{page_name}: the Steam bundle must be a secondary purchase option")
        return errors

    sections = re.findall(r"<section\b[^>]*>.*?</section>", text, flags=re.DOTALL)
    feature = next((section for section in sections if 'id="vitalis-bundle-title"' in section), "")
    feature_parser = PageParser()
    feature_parser.feed(feature)
    if not any(link["href"] == BUNDLE_URL for link in feature_parser.links):
        errors.append(f"{page_name}: the bundle feature must link to Steam")
    if [image.get("src") for image in feature_parser.images] != [BUNDLE_CAPSULE]:
        errors.append(f"{page_name}: the bundle feature must use the local Steam capsule")
    if (
        "Vitalis Business Simulations" not in feature
        or "Family Office Simulator and Main Street Operator" not in feature
        or re.findall(r"\d+%", feature) != ["15%"]
        or re.search(r"[$€£]\s*\d", feature)
    ):
        errors.append(f"{page_name}: the bundle feature must show both games and only the standard 15% discount")

    return errors


def main() -> int:
    errors: list[str] = []
    public_pages = sorted(ROOT.glob("*.html"))
    if not public_pages:
        errors.append("No public HTML pages were found.")
    for required_page in (*MSO_RELEASE_PAGES, "family-office-simulator.html"):
        if not (ROOT / required_page).is_file():
            errors.append(f"{required_page}: required release page is missing")

    for page in public_pages:
        text = page.read_text(encoding="utf-8")
        parser = PageParser()
        parser.feed(text)
        errors.extend(_page_errors(page, text, parser))
        if page.name in MSO_RELEASE_PAGES:
            errors.extend(_mso_errors(page.name, text, parser))
        if page.name in (*BUNDLE_FEATURE_PAGES, *BUNDLE_PRODUCT_PAGES):
            errors.extend(_bundle_errors(page.name, text, parser))
        if page.name in ("index.html", MSO_PAGE, "dealer-principal.html") and "Steam Next Fest" in text:
            errors.append(f"{page.name}: expired event promotion remains on a live demo page")

    active_text = "\n".join(
        (ROOT / name).read_text(encoding="utf-8")
        for name in ACTIVE_DOCUMENTS
        if (ROOT / name).exists()
    ).casefold()
    if OLD_PUBLIC_EMAIL in active_text:
        errors.append("Active documentation contains the retired public email address.")

    design_text = (ROOT / "DESIGN.md").read_text(encoding="utf-8") if (ROOT / "DESIGN.md").exists() else ""
    for required_heading in (
        "## Vitalis-wide design standard",
        "## Impeccable pilot policy",
    ):
        if required_heading not in design_text:
            errors.append(f"DESIGN.md is missing protected current guidance: {required_heading}")

    product_text = (ROOT / "PRODUCT.md").read_text(encoding="utf-8") if (ROOT / "PRODUCT.md").exists() else ""
    if "Steam is the canonical source for complete Family Office Simulator patch notes." not in product_text:
        errors.append("PRODUCT.md is missing the current FOS update-authority rule.")

    dp_path = ROOT / "dealer-principal.html"
    dp_text = dp_path.read_text(encoding="utf-8") if dp_path.exists() else ""
    for protected_marker in (
        "Free demo available · Full game coming soon",
        "Play the free demo on Steam",
        "Wishlist the full game",
        "Free demo available now",
    ):
        if protected_marker not in dp_text:
            errors.append(f"DP public demo markers are missing: {protected_marker}")

    latest_path = ROOT / "latest.html"
    latest_text = latest_path.read_text(encoding="utf-8") if latest_path.exists() else ""
    for protected_marker in (
        'id="update-2026-10-19-fos"',
        'id="update-2026-10-19-next-fest"',
        'id="update-2026-10-05-staffing-mortgages-operations"',
        'datetime="2026-07-28"',
        "Steam remains the canonical feed for every patch and hotfix.",
    ):
        if protected_marker not in latest_text:
            errors.append(f"latest.html is missing protected update history/context: {protected_marker}")
    for legacy in LEGACY_FILES:
        if legacy.casefold() in active_text:
            errors.append(f"Active documentation references deleted legacy file {legacy}.")

    javascript = "\n".join(
        path.read_text(encoding="utf-8") for path in sorted(ROOT.glob("*.js"))
    )
    if len(re.findall(r"\bbeTracker\s*\.\s*t\s*\(", javascript)) != 1:
        errors.append("Metricool must initialize exactly once across active JavaScript.")
    if javascript.count(TRACKER_URL) != 1 or javascript.count(TRACKER_HASH) != 1:
        errors.append("Metricool loader URL or approved hash is missing or duplicated.")

    if errors:
        print("Site validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"Site validation passed for {len(public_pages)} public HTML pages.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
