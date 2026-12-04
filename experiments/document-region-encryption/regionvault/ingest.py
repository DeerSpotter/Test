"""Candidate labels for operator review. Labels never grant permission."""
import re

PATTERNS = {
    "bank_candidate": r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b",
    "price_candidate": r"\$\s?\d|unit\s*cost|bom\s*cost",
    "identifier_candidate": r"\b\d{3}-\d{2}-\d{4}\b",
    "measurement_candidate": r"\d\s*(?:Pa|kPa|MPa|m/s|mm|cm|V|mA|Hz)\b",
}


def propose(pdf):
    for page in pdf:
        blocks = page.get_text("blocks")
        for x0, y0, x1, y1, raw, number, kind in blocks:
            if kind or not raw.strip():
                continue
            labels = [label for label, pattern in PATTERNS.items() if re.search(pattern, raw, re.I)]
            yield dict(id=f"p{page.number}_b{number}", alias=labels[0] if labels else "unclassified",
                       candidates=labels, value=raw.strip(), page=page.number,
                       bounds=[x0, y0, x1, y1], depends_on=[])
