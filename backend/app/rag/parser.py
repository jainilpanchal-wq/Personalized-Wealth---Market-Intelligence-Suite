"""
SEC filing HTML parser.

Extracts structured text sections from SEC 10-K / 10-Q HTML documents.
Targets the standard Item headings used in annual and quarterly reports:
  - Item 1A. Risk Factors
  - Item 1B. Unresolved Staff Comments
  - Item 7.  Management's Discussion and Analysis
  - Item 7A. Quantitative and Qualitative Disclosures About Market Risk
  - Item 8.  Financial Statements
  - Item 9A. Controls and Procedures

The parser is intentionally lenient — SEC filings vary widely in HTML
structure, so we use multiple extraction strategies with fallbacks.
"""
import re
from dataclasses import dataclass
from typing import List

import structlog
from bs4 import BeautifulSoup, NavigableString, Tag

logger = structlog.get_logger(__name__)

# Section headings we care about (ordered by priority for risk analysis)
TARGET_SECTIONS = [
    "Item 1A",   # Risk Factors — highest priority
    "Item 1B",   # Unresolved Staff Comments
    "Item 7",    # MD&A
    "Item 7A",   # Market Risk
    "Item 8",    # Financial Statements
    "Item 9A",   # Controls and Procedures
    "Item 2",    # Properties (sometimes contains risk info)
    "Item 3",    # Legal Proceedings
]

# Regex to detect section headings in text
_SECTION_HEADING_RE = re.compile(
    r"(?i)item\s+(\d+[A-Z]?)\s*[.\-–—]?\s*(.{5,80})",
    re.IGNORECASE,
)

# Whitespace normalisation
_MULTI_WHITESPACE_RE = re.compile(r"\s{3,}")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")


@dataclass
class FilingSection:
    """A single extracted section from an SEC filing."""
    section_title: str   # e.g. "Item 1A. Risk Factors"
    text: str            # Cleaned plain text content


def parse_filing_sections(html: str) -> List[FilingSection]:
    """
    Parse an SEC filing HTML document and extract text by section heading.

    Returns a list of FilingSection objects, one per detected section.
    Falls back to extracting the full document body if no sections are found.
    """
    soup = BeautifulSoup(html, "lxml")

    # Remove script, style, and navigation elements
    for tag in soup(["script", "style", "nav", "header", "footer", "noscript"]):
        tag.decompose()

    sections = _extract_by_headings(soup)

    if not sections:
        # Fallback: treat the entire document as one section
        logger.warning("no_sections_found_using_full_text")
        full_text = _clean_text(soup.get_text(separator="\n"))
        if full_text.strip():
            sections = [FilingSection(section_title="Full Document", text=full_text)]

    logger.info("sections_parsed", count=len(sections), titles=[s.section_title for s in sections])
    return sections


def _extract_by_headings(soup: BeautifulSoup) -> List[FilingSection]:
    """
    Strategy 1: Find explicit heading tags (h1–h4) or bold/strong elements
    that match the Item N pattern, then collect the text that follows.
    """
    sections: List[FilingSection] = []

    # Collect all candidate heading elements
    heading_candidates = soup.find_all(
        lambda tag: tag.name in ("h1", "h2", "h3", "h4", "b", "strong", "p")
        and _is_section_heading(tag.get_text(strip=True))
    )

    if not heading_candidates:
        return _extract_by_text_scan(soup)

    for i, heading_tag in enumerate(heading_candidates):
        heading_text = _normalise_heading(heading_tag.get_text(strip=True))
        if not _is_target_section(heading_text):
            continue

        # Collect text between this heading and the next
        content_parts: List[str] = []
        next_heading = heading_candidates[i + 1] if i + 1 < len(heading_candidates) else None

        for sibling in heading_tag.next_siblings:
            if next_heading and sibling == next_heading:
                break
            if isinstance(sibling, NavigableString):
                content_parts.append(str(sibling))
            elif isinstance(sibling, Tag):
                content_parts.append(sibling.get_text(separator=" "))

        text = _clean_text("\n".join(content_parts))
        if len(text) > 100:  # Skip trivially short sections
            sections.append(FilingSection(section_title=heading_text, text=text))

    return sections


def _extract_by_text_scan(soup: BeautifulSoup) -> List[FilingSection]:
    """
    Strategy 2: Scan the full text for Item N patterns and split on them.
    Used when the HTML has no semantic heading structure.
    """
    full_text = soup.get_text(separator="\n")
    lines = full_text.split("\n")

    sections: List[FilingSection] = []
    current_title: str | None = None
    current_lines: List[str] = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        match = _SECTION_HEADING_RE.match(stripped)
        if match and _is_target_section(stripped):
            # Save previous section
            if current_title and current_lines:
                text = _clean_text("\n".join(current_lines))
                if len(text) > 100:
                    sections.append(FilingSection(section_title=current_title, text=text))

            current_title = _normalise_heading(stripped)
            current_lines = []
        elif current_title:
            current_lines.append(stripped)

    # Save last section
    if current_title and current_lines:
        text = _clean_text("\n".join(current_lines))
        if len(text) > 100:
            sections.append(FilingSection(section_title=current_title, text=text))

    return sections


def _is_section_heading(text: str) -> bool:
    """Return True if the text looks like an SEC Item heading."""
    return bool(_SECTION_HEADING_RE.match(text.strip()))


def _is_target_section(heading: str) -> bool:
    """Return True if the heading matches one of our target sections."""
    heading_upper = heading.upper()
    return any(target.upper() in heading_upper for target in TARGET_SECTIONS)


def _normalise_heading(text: str) -> str:
    """Normalise a section heading to a clean, consistent format."""
    # Collapse whitespace
    text = re.sub(r"\s+", " ", text).strip()
    # Capitalise "Item" consistently
    text = re.sub(r"(?i)^item\s+", "Item ", text)
    return text[:120]  # Cap heading length


def _clean_text(text: str) -> str:
    """
    Clean extracted plain text:
    - Normalise whitespace
    - Remove excessive blank lines
    - Strip leading/trailing whitespace
    """
    # Replace tabs and non-breaking spaces
    text = text.replace("\t", " ").replace("\xa0", " ")
    # Collapse runs of 3+ spaces to a single space
    text = _MULTI_WHITESPACE_RE.sub("  ", text)
    # Collapse runs of 3+ newlines to two
    text = _MULTI_NEWLINE_RE.sub("\n\n", text)
    return text.strip()
