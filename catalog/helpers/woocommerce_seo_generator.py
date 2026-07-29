"""
WooCommerce SEO Generator — single source of truth for product SEO metadata.

Generates SEO title, meta description, and focus keyphrase for WooCommerce
products using deterministic template-based logic. Contains no AI, no API
calls, and no external dependencies.

The module provides reusable product name parsing helpers that extract
structured information (brand, model, capacity, interface, color, form factor)
from raw product names. These helpers are public so that future generators
(AI descriptions, FAQ, OpenGraph, Twitter) can reuse the parsed data.

Usage:
    >>> seo = generate_product_seo({"Name": "Samsung 990 PRO 1TB"})
    >>> seo["seo_title"]
    'Samsung 990 PRO 1TB — купити в Україні | Gadgeto'

    >>> parsed = parse_product_name("Samsung 990 PRO 1TB")
    >>> parsed.brand
    'Samsung'
    >>> parsed.capacity
    '1TB'
"""

import re
import html
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple


# ═══════════════════════════════════════════════════════════════════════════════
# Product name parsing — reusable helpers
# ═══════════════════════════════════════════════════════════════════════════════

# ── Known brand names (ordered by length descending for greedy matching) ──────
_KNOWN_BRANDS: List[str] = sorted(
    [
        "Samsung", "Kingston", "Western Digital", "WD", "Seagate",
        "Crucial", "Intel", "AMD", "ADATA", "Corsair", "G.Skill",
        "Team Group", "TeamGroup", "Transcend", "Silicon Power",
        "Patriot", "PNY", "Lexar", "Micron", "SK hynix", "Hynix",
        "Toshiba", "Hitachi", "HGST", "Fujitsu", "Dell", "HP",
        "Lenovo", "ASUS", "Acer", "Apple", "MSI", "Gigabyte",
        "ASRock", "EVGA", "Zotac", "Palit", "Gainward", "Inno3D",
        "Noctua", "be quiet", "Cooler Master", "DeepCool",
        "Thermalright", "Arctic", "Fractal Design", "NZXT",
        "Lian Li", "Phanteks", "Corsair", "Logitech", "Razer",
        "SteelSeries", "HyperX", "Kingston", "TP-Link", "Netgear",
        "Ubiquiti", "MikroTik", "Cisco", "Huawei", "Xiaomi",
        "Realtek", "Broadcom", "Marvell", "NVIDIA", "AMD Radeon",
        "Matrox", "Sonnet", "StarTech", "Delock", "Ugreen",
        "Anker", "Belkin", "APC", "CyberPower", "Eaton",
        "Yamaha", "Pioneer", "LG", "Sony", "Panasonic",
        "Epson", "Canon", "Brother", "Kyocera", "Xerox",
        "ViewSonic", "BenQ", "AOC", "Philips", "Iiyama",
    ],
    key=lambda s: (-len(s), s),
)

# ── Capacity patterns (GB, TB, MB, PB) ───────────────────────────────────────
_CAPACITY_RE = re.compile(
    r"(\d+[\s]*(?:ГБ|GB|TB|ТБ|MB|МБ|PB|ПБ))",
    re.IGNORECASE,
)

# ── Interface patterns ───────────────────────────────────────────────────────
_INTERFACE_PATTERNS: List[Tuple[str, str]] = [
    # NVMe variants
    (r"\bNVMe\b", "NVMe"),
    (r"\bM\.2\b", "M.2"),
    (r"\bPCIe\s*(?:Gen\s*)?[3456]\b", "PCIe"),
    (r"\bPCI\s*Express\b", "PCIe"),
    # SATA variants
    (r"\bSATA\s*(?:III|3|II|2|I|1)?\b", "SATA"),
    (r"\bmSATA\b", "mSATA"),
    # USB variants
    (r"\bUSB\s*(?:3\.0|3\.1|3\.2|2\.0|4|C)\b", "USB"),
    (r"\bUSB-C\b", "USB-C"),
    (r"\bThunderbolt\s*[34]?\b", "Thunderbolt"),
    # Display interfaces
    (r"\bHDMI\s*(?:2\.0|2\.1)?\b", "HDMI"),
    (r"\bDisplayPort\s*(?:1\.2|1\.4|2\.0)?\b", "DisplayPort"),
    (r"\bDVI\b", "DVI"),
    (r"\bVGA\b", "VGA"),
    # Network
    (r"\bEthernet\b", "Ethernet"),
    (r"\bWi-Fi\s*[56E]?\b", "Wi-Fi"),
    (r"\bBluetooth\s*[0-9.]+\b", "Bluetooth"),
    # Memory
    (r"\bDDR[345]\b", lambda m: m.group(0)),
    (r"\bLPDDR[45]\b", lambda m: m.group(0)),
    # Storage form factors
    (r"\b2\.5\"\b", "2.5\""),
    (r"\b3\.5\"\b", "3.5\""),
]

# ── Color patterns ───────────────────────────────────────────────────────────
_COLOR_PATTERNS: List[Tuple[str, str]] = [
    (r"\bBlack\b", "Black"),
    (r"\bWhite\b", "White"),
    (r"\bSilver\b", "Silver"),
    (r"\bGray\b", "Gray"),
    (r"\bGrey\b", "Grey"),
    (r"\bRed\b", "Red"),
    (r"\bBlue\b", "Blue"),
    (r"\bGreen\b", "Green"),
    (r"\bGold\b", "Gold"),
    (r"\bRose\s*Gold\b", "Rose Gold"),
    (r"\bSpace\s*Gray\b", "Space Gray"),
    (r"\bSpace\s*Grey\b", "Space Grey"),
    (r"\bMidnight\s*(?:Blue|Green)?\b", "Midnight"),
    (r"\bStarlight\b", "Starlight"),
    (r"\bGraphite\b", "Graphite"),
    (r"\bTitanium\b", "Titanium"),
]

# ── Form factor patterns ─────────────────────────────────────────────────────
_FORM_FACTOR_PATTERNS: List[Tuple[str, str]] = [
    (r"\bATX\b", "ATX"),
    (r"\bMicro-?ATX\b", "Micro-ATX"),
    (r"\bMini-?ITX\b", "Mini-ITX"),
    (r"\bE-?ATX\b", "E-ATX"),
    (r"\bSFX\b", "SFX"),
    (r"\bTFX\b", "TFX"),
    (r"\bM\.2\b", "M.2"),
    (r"\b2\.5\"\b", "2.5\""),
    (r"\b3\.5\"\b", "3.5\""),
    (r"\bFull\s*Tower\b", "Full Tower"),
    (r"\bMid\s*Tower\b", "Mid Tower"),
    (r"\bMini\s*Tower\b", "Mini Tower"),
    (r"\bSFF\b", "SFF"),
    (r"\bUltrabook\b", "Ultrabook"),
    (r"\bConvertible\b", "Convertible"),
    (r"\bLaptop\b", "Laptop"),
    (r"\bNotebook\b", "Notebook"),
]


@dataclass
class ParsedProductName:
    """
    Structured representation of a parsed product name.

    All fields are optional strings or lists. Fields that could not be
    extracted from the product name are set to empty string or empty list.

    Future generators (AI descriptions, FAQ, OpenGraph, Twitter) can
    access these fields directly without re-parsing the product name.

    Attributes:
        brand: Extracted brand name (e.g. "Samsung").
        model: Extracted model identifier (e.g. "990 PRO").
        capacity: Extracted capacity (e.g. "1TB").
        interface: Extracted interface (e.g. "NVMe").
        color: Extracted color (e.g. "Black").
        form_factor: Extracted form factor (e.g. "M.2").
        raw: The original raw product name.
        cleaned: The cleaned product name (HTML stripped, entities unescaped).
    """
    brand: str = ""
    model: str = ""
    capacity: str = ""
    interface: str = ""
    color: str = ""
    form_factor: str = ""
    raw: str = ""
    cleaned: str = ""


def _clean_name(name: str) -> str:
    """
    Clean a product name for use in SEO fields.

    - Strips leading/trailing whitespace
    - Removes HTML tags
    - Unescapes HTML entities (e.g. ``&`` → ``&``)
    - Collapses multiple spaces into one

    Args:
        name: Raw product name.

    Returns:
        Cleaned product name string, or empty string if input is empty/falsy.
    """
    name = (name or "").strip()
    if not name:
        return ""

    # Remove HTML tags
    name = re.sub(r"<[^>]+>", "", name)
    # Unescape HTML entities
    name = html.unescape(name)
    # Collapse multiple spaces
    name = re.sub(r"\s{2,}", " ", name)

    return name.strip()


def normalize_brand(name: str) -> str:
    """
    Extract and normalize the brand name from a product name.

    Matches against a known list of brand names. Returns the brand name
    that appears **earliest** in the product name (leftmost match), in
    its canonical form. Returns empty string if no known brand is found.

    This ensures that when multiple brand names appear in a product name
    (e.g. "Dell Latitude 7420 Intel Core i7"), the primary brand ("Dell")
    is correctly identified rather than a secondary brand ("Intel").

    Args:
        name: Product name string (cleaned or raw).

    Returns:
        Canonical brand name, or empty string.
    """
    best_brand = ""
    best_pos = len(name) + 1  # position beyond the string

    for brand in _KNOWN_BRANDS:
        # Case-insensitive search at word boundary
        pattern = re.compile(
            r"\b" + re.escape(brand) + r"\b",
            re.IGNORECASE,
        )
        match = pattern.search(name)
        if match and match.start() < best_pos:
            best_brand = brand
            best_pos = match.start()

    return best_brand


def normalize_capacity(name: str) -> str:
    """
    Extract capacity information from a product name.

    Returns the first capacity match (e.g. "1TB", "500GB") with a
    normalized space between number and unit. Returns empty string
    if no capacity is found.

    Args:
        name: Product name string.

    Returns:
        Normalized capacity string, or empty string.
    """
    match = _CAPACITY_RE.search(name)
    if not match:
        return ""

    raw = match.group(1)
    # Normalize: remove spaces between number and unit, uppercase
    normalized = re.sub(r"\s+", "", raw).upper()
    # Normalize Ukrainian/English unit abbreviations
    normalized = normalized.replace("ГБ", "GB")
    normalized = normalized.replace("ТБ", "TB")
    normalized = normalized.replace("МБ", "MB")
    normalized = normalized.replace("ПБ", "PB")
    return normalized


def normalize_interface(name: str) -> str:
    """
    Extract interface information from a product name.

    Returns the first matching interface name, or empty string if none
    is found.

    Args:
        name: Product name string.

    Returns:
        Interface name string, or empty string.
    """
    for pattern, replacement in _INTERFACE_PATTERNS:
        match = re.search(pattern, name, re.IGNORECASE)
        if match:
            if callable(replacement):
                return replacement(match)
            return replacement
    return ""


def normalize_color(name: str) -> str:
    """
    Extract color information from a product name.

    Returns the first matching color name, or empty string if none
    is found.

    Args:
        name: Product name string.

    Returns:
        Color name string, or empty string.
    """
    for pattern, replacement in _COLOR_PATTERNS:
        if re.search(pattern, name, re.IGNORECASE):
            return replacement
    return ""


def normalize_form_factor(name: str) -> str:
    """
    Extract form factor information from a product name.

    Returns the first matching form factor, or empty string if none
    is found.

    Args:
        name: Product name string.

    Returns:
        Form factor string, or empty string.
    """
    for pattern, replacement in _FORM_FACTOR_PATTERNS:
        if re.search(pattern, name, re.IGNORECASE):
            return replacement
    return ""


def normalize_model(name: str, brand: str = "") -> str:
    """
    Extract a model identifier from a product name.

    The model is the portion of the product name after the brand name,
    with common noise words and marketing phrases removed.

    Args:
        name: Product name string.
        brand: Optional brand name to strip from the beginning.

    Returns:
        Model identifier string, or the cleaned name if no model
        can be isolated.
    """
    model = name

    # Strip brand from the beginning if provided
    if brand and model.lower().startswith(brand.lower()):
        model = model[len(brand):].strip()

    # Remove leading/trailing punctuation and noise
    model = model.strip(" -–—,;:")

    return model if model else name


def parse_product_name(name: str) -> ParsedProductName:
    """
    Parse a product name into structured components.

    This is the main entry point for product name parsing. It extracts
    brand, model, capacity, interface, color, and form factor from a
    raw product name. The parsed result can be reused by future
    generators (AI descriptions, FAQ, OpenGraph, Twitter) without
    re-parsing.

    Args:
        name: Raw product name.

    Returns:
        A ParsedProductName dataclass instance.
    """
    cleaned = _clean_name(name)
    if not cleaned:
        return ParsedProductName(raw=name, cleaned="")

    brand = normalize_brand(cleaned)
    model = normalize_model(cleaned, brand)
    capacity = normalize_capacity(cleaned)
    interface = normalize_interface(cleaned)
    color = normalize_color(cleaned)
    form_factor = normalize_form_factor(cleaned)

    return ParsedProductName(
        brand=brand,
        model=model,
        capacity=capacity,
        interface=interface,
        color=color,
        form_factor=form_factor,
        raw=name,
        cleaned=cleaned,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# SEO generation
# ═══════════════════════════════════════════════════════════════════════════════


def _remove_duplicate_words(text: str) -> str:
    """
    Remove duplicate words from text while preserving original word order.

    Only the first occurrence of each case-insensitive word is kept.
    Punctuation characters are stripped during comparison but preserved
    in the output for the kept occurrence.

    Args:
        text: Input text string.

    Returns:
        Text with duplicate words removed.
    """
    seen: Set[str] = set()
    words: list = []
    for word in text.split():
        # Strip surrounding punctuation for comparison
        lower = word.lower().strip(".,;:!?\"'()[]{}—–-")
        if not lower:
            words.append(word)
        elif lower not in seen:
            seen.add(lower)
            words.append(word)
    return " ".join(words)


def _generate_seo_title(product_name: str, parsed: ParsedProductName) -> str:
    """
    Generate an SEO title from a product name.

    Template::

        {Product Name} — купити в Україні | Gadgeto

    Rules:
        - No HTML
        - UTF-8
        - Never empty
        - Avoid duplicated words
        - Target approximately 60–75 characters when possible
        - Do NOT blindly truncate product names — Google can truncate
          titles itself
        - Only shorten if the title becomes extremely long (>95 chars)
        - Preserve the complete product model and important specifications

    Args:
        product_name: Cleaned product name.
        parsed: Parsed product information.

    Returns:
        SEO title string (never empty if product_name is non-empty).
    """
    suffix = " — купити в Україні | Gadgeto"

    # ── Attempt 1: Full product name ─────────────────────────────────────
    title = f"{product_name}{suffix}"
    title = _remove_duplicate_words(title)

    if len(title) <= 95:
        return title

    # ── Attempt 2: Use model + key specs instead of full name ────────────
    # Build a shorter version using parsed components
    parts = []
    if parsed.brand:
        parts.append(parsed.brand)
    if parsed.model:
        parts.append(parsed.model)
    else:
        parts.append(product_name)

    short_name = " ".join(parts)
    title = f"{short_name}{suffix}"
    title = _remove_duplicate_words(title)

    if len(title) <= 95:
        return title

    # ── Attempt 3: Force truncate with ellipsis at 92 chars ──────────────
    return title[:92] + "..."


def _generate_meta_description(
    product_name: str,
    parsed: ParsedProductName,
) -> str:
    """
    Generate a meta description from a product name and parsed info.

    The description includes useful product information when available:
    brand, capacity, interface, form factor, color.

    Template::

        Купуйте {Product Name} в Gadgeto. {Key specs}.
        Гарантія якості, швидка доставка по Україні та вигідні ціни.

    Rules:
        - No HTML
        - Never empty
        - Remove duplicated spaces
        - Target approximately 120–160 characters when possible

    Args:
        product_name: Cleaned product name.
        parsed: Parsed product information.

    Returns:
        Meta description string (never empty if product_name is non-empty).
    """
    # Build a specs fragment from parsed components
    spec_parts: List[str] = []
    if parsed.capacity:
        spec_parts.append(parsed.capacity)
    if parsed.interface:
        spec_parts.append(parsed.interface)
    if parsed.form_factor:
        spec_parts.append(parsed.form_factor)
    if parsed.color:
        spec_parts.append(parsed.color)

    specs = ", ".join(spec_parts)

    if specs:
        description = (
            f"Купуйте {product_name} в Gadgeto. "
            f"{specs}. "
            f"Гарантія якості, швидка доставка по Україні та вигідні ціни."
        )
    else:
        description = (
            f"Купуйте {product_name} в Gadgeto. "
            f"Гарантія якості, швидка доставка по Україні та вигідні ціни."
        )

    # Remove duplicated spaces
    description = re.sub(r"\s{2,}", " ", description).strip()

    if len(description) > 160:
        description = description[:157] + "..."

    return description


def _generate_focus_keyphrase(parsed: ParsedProductName) -> str:
    """
    Generate a focus keyphrase from parsed product information.

    The keyphrase is a clean search phrase built from the brand and model,
    without marketing phrases, duplicated specifications, or unnecessary
    words.

    Examples::

        Samsung 990 PRO 1TB
        Dell Latitude 7420
        Kingston NV2 500GB

    The capacity is only appended if it is NOT already present in the
    model string, avoiding duplication (e.g. "Samsung 990 PRO 1TB 1TB").

    Args:
        parsed: Parsed product information.

    Returns:
        Focus keyphrase string.
    """
    parts: List[str] = []
    if parsed.brand:
        parts.append(parsed.brand)
    if parsed.model:
        parts.append(parsed.model)
    elif parsed.cleaned:
        parts.append(parsed.cleaned)

    # Only append capacity if it's not already in the model string
    if parsed.capacity and parsed.model:
        if parsed.capacity.upper() not in parsed.model.upper():
            parts.append(parsed.capacity)
    elif parsed.capacity:
        parts.append(parsed.capacity)

    if parts:
        return " ".join(parts)

    # Fallback: use the cleaned product name
    return parsed.cleaned


# ═══════════════════════════════════════════════════════════════════════════════
# Public API
# ═══════════════════════════════════════════════════════════════════════════════


def generate_product_seo(product: dict) -> Dict[str, str]:
    """
    Generate SEO metadata for a WooCommerce product.

    This is the **single entry point** for all SEO generation in the import
    pipeline. Returns a dict with three keys:

    ``seo_title``
        SEO title for the product ``<title>`` tag and search snippet.
    ``meta_description``
        Meta description for search engine result snippets.
    ``focus_keyphrase``
        Focus keyphrase for SEO plugins (e.g. Yoast, Rank Math).

    The function is:

    - **Fully typed** — all inputs and outputs have type annotations.
    - **Deterministic** — same input always produces the same output.
    - **Self-contained** — contains no AI, no API calls, no external
      dependencies. Only uses Python standard library.

    Args:
        product: Product dict. Must contain a ``"Name"`` key with the
            product name as a string.

    Returns:
        A dict with keys ``seo_title``, ``meta_description``, and
        ``focus_keyphrase``.

    Raises:
        KeyError: If the product dict does not contain a ``"Name"`` key.
        ValueError: If the product name is empty after cleaning.
    """
    if "Name" not in product:
        raise KeyError(
            "Product dict must contain a 'Name' key."
        )

    raw_name = product["Name"]
    cleaned = _clean_name(raw_name)

    if not cleaned:
        raise ValueError(
            "Product name is empty after cleaning (SKU: "
            f"{product.get('supplier_sku', 'unknown')})."
        )

    # Parse the product name once — parsed data is available for
    # future generators (AI descriptions, FAQ, OpenGraph, Twitter)
    parsed = parse_product_name(raw_name)

    return {
        "seo_title": _generate_seo_title(cleaned, parsed),
        "meta_description": _generate_meta_description(cleaned, parsed),
        "focus_keyphrase": _generate_focus_keyphrase(parsed),
    }