import json
import logging
import math
import os
import re
from datetime import datetime
from typing import Optional

from celery import shared_task
from django.apps import apps
from django.utils import timezone

logger = logging.getLogger(__name__)

# ── Path A: Digital PDF via pdfplumber ────────────────────────────────────────

def _try_pdf_text(file_path: str):
    """
    Extract embedded text and tables from a digital PDF.
    Returns (text, tables) or (None, []) when text is too sparse.
    tables is a list of 2-D arrays: list[list[list[str|None]]].
    """
    try:
        import pdfplumber
        text_parts: list[str] = []
        all_tables: list = []
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                t = page.extract_text()
                if t:
                    text_parts.append(t)
                # Prefer ruled-line detection; fall back to text-whitespace strategy
                tables = page.extract_tables(
                    {'vertical_strategy': 'lines', 'horizontal_strategy': 'lines'}
                )
                if not tables:
                    tables = page.extract_tables(
                        {'vertical_strategy': 'text', 'horizontal_strategy': 'text',
                         'snap_tolerance': 4, 'intersection_tolerance': 4}
                    )
                all_tables.extend(tables or [])
        text = '\n'.join(text_parts)
        return (text, all_tables) if len(text) > 50 else (None, [])
    except Exception:
        return (None, [])


# ── Image loading (Paths B & C) ───────────────────────────────────────────────

def _load_images(file_path: str) -> list:
    import cv2
    import numpy as np

    ext = os.path.splitext(file_path)[1].lower()
    if ext == '.pdf':
        from pdf2image import convert_from_path
        pil_images = convert_from_path(file_path, dpi=300)
        return [cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR) for img in pil_images]

    img = cv2.imread(file_path)
    if img is None:
        raise ValueError(f'Cannot read image: {file_path}')
    return [img]


# ── OpenCV preprocessing ──────────────────────────────────────────────────────

def _deskew(img):
    """Detect skew angle via Hough lines and rotate to correct it."""
    import cv2
    import numpy as np

    edges = cv2.Canny(img, 50, 150, apertureSize=3)
    lines = cv2.HoughLinesP(
        edges, 1, math.pi / 180,
        threshold=100, minLineLength=100, maxLineGap=10,
    )
    if lines is None:
        return img

    angles = []
    for line in lines:
        x1, y1, x2, y2 = line[0]
        if x2 != x1:
            angle = math.degrees(math.atan2(y2 - y1, x2 - x1))
            if abs(angle) < 45:
                angles.append(angle)

    if not angles:
        return img

    median_angle = float(np.median(angles))
    if abs(median_angle) < 0.5:
        return img

    h, w = img.shape[:2]
    M = cv2.getRotationMatrix2D((w // 2, h // 2), median_angle, 1.0)
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def _binarize(gray):
    """
    Adaptive binarization: try Otsu first, fall back to adaptive Gaussian threshold.

    Otsu works well for real scans (clean bimodal histogram) but fails on:
    - Warmth-tinted photos (shifted background histogram)
    - High-noise images where noise dominates one mode
    We detect failure by measuring black-pixel density: invoice text typically
    occupies 5–35% of the image. Outside that range, adaptive threshold is safer.
    """
    import cv2
    import numpy as np

    _, binary_otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    density = float(np.sum(binary_otsu == 0)) / binary_otsu.size
    if 0.04 <= density <= 0.35:
        return binary_otsu

    # Otsu produced an unreasonable result — use adaptive Gaussian threshold
    return cv2.adaptiveThreshold(
        gray, 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        blockSize=15, C=8,
    )


def _preprocess(img):
    """
    Full preprocessing pipeline: upscale → CLAHE → bilateral filter →
    adaptive binarization (Otsu with quality guard) → deskew.
    """
    import cv2

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img.copy()

    # Upscale if narrower than 1500px (below ~150 DPI for A4)
    h, w = gray.shape
    if w < 1500:
        scale = min(2.5, 1800 / w)
        gray = cv2.resize(
            gray, (int(w * scale), int(h * scale)),
            interpolation=cv2.INTER_CUBIC,
        )

    # CLAHE — adaptive contrast; helps faded or unevenly lit scans
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    gray = clahe.apply(gray)

    # Bilateral filter — edge-preserving noise reduction (d=7 is faster, less aggressive)
    gray = cv2.bilateralFilter(gray, d=7, sigmaColor=50, sigmaSpace=50)

    return _deskew(_binarize(gray))


# ── PaddleOCR (lazy singleton) ────────────────────────────────────────────────

_paddle_instance = None
_structure_instance = None
_structure_available: Optional[bool] = None  # None=untried, True=ok, False=unavailable


def _get_paddle():
    global _paddle_instance
    if _paddle_instance is None:
        try:
            from paddleocr import PaddleOCR
        except ImportError as exc:
            raise RuntimeError(
                "paddleocr is not installed. Run: pip install paddlepaddle==2.6.2 paddleocr==2.7.3"
            ) from exc
        use_gpu = os.getenv('PADDLE_USE_GPU', 'False').lower() == 'true'
        _paddle_instance = PaddleOCR(
            use_angle_cls=True,
            lang='en',
            use_gpu=use_gpu,
            show_log=False,
            # Tuned detector params:
            # Lower det_db_thresh catches smaller/faded text
            # Higher unclip_ratio expands boxes to capture wide chars & diacritics
            # Lower drop_score keeps borderline-confident words (our confidence layer filters)
            det_db_thresh=0.3,
            det_db_box_thresh=0.5,
            det_db_unclip_ratio=1.8,
            drop_score=0.4,
        )
    return _paddle_instance


def _get_structure():
    """
    Lazy-load PaddleOCR PPStructure for layout + table detection.
    Downloads ~200 MB of structure models on first call.
    Returns None gracefully if unavailable.
    """
    global _structure_instance, _structure_available
    if _structure_available is False:
        return None
    if _structure_instance is None:
        try:
            from paddleocr import PPStructure
            use_gpu = os.getenv('PADDLE_USE_GPU', 'False').lower() == 'true'
            _structure_instance = PPStructure(
                show_log=False,
                use_gpu=use_gpu,
                table=True,
                ocr=True,
                layout=True,
            )
            _structure_available = True
        except Exception as exc:
            logger.warning('PPStructure unavailable (%s); falling back to Y-band clustering.', exc)
            _structure_available = False
            return None
    return _structure_instance


def _run_ocr(images: list) -> tuple:
    """
    Run PaddleOCR on preprocessed images.
    Returns (full_text, word_list) where each word is:
      {'text': str, 'conf': float, 'box': [[x,y], [x,y], [x,y], [x,y]]}
    The 'box' key is required for line-item table detection via Y-band clustering.
    """
    ocr = _get_paddle()
    text_parts: list[str] = []
    words: list[dict] = []

    for img in images:
        result = ocr.ocr(img, cls=True)
        if not result:
            continue
        page_lines: list[str] = []
        for page in result:
            if not page:
                continue
            for line in page:
                box, (text, conf) = line
                if text.strip():
                    page_lines.append(text)
                    words.append({'text': text, 'conf': float(conf), 'box': box})
        text_parts.append('\n'.join(page_lines))

    return '\n'.join(text_parts), words


def _ppstructure_tables(raw_images: list) -> list:
    """
    Run PPStructure layout analysis on the original (colour) images.
    Returns a list of 2-D cell arrays extracted from detected table regions,
    ready to pass into _detect_line_items_pdfplumber() which already knows
    how to parse that format.

    PPStructure emits table regions as HTML; we parse that into rows×cols.
    Falls back to [] if PPStructure is unavailable or finds no tables.
    """
    engine = _get_structure()
    if engine is None:
        return []

    from html.parser import HTMLParser

    class _TableParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.rows: list[list[str]] = []
            self._row: Optional[list[str]] = None
            self._cell = ''
            self._in_cell = False

        def handle_starttag(self, tag, attrs):
            if tag == 'tr':
                self._row = []
            elif tag in ('td', 'th'):
                self._in_cell = True
                self._cell = ''

        def handle_endtag(self, tag):
            if tag in ('td', 'th') and self._row is not None:
                self._row.append(self._cell.strip())
                self._in_cell = False
            elif tag == 'tr' and self._row is not None:
                self.rows.append(self._row)
                self._row = None

        def handle_data(self, data):
            if self._in_cell:
                self._cell += data

    all_tables: list = []
    for img in raw_images:
        try:
            result = engine(img)
            for region in (result or []):
                if region.get('type', '').lower() != 'table':
                    continue
                html = region.get('res', {}).get('html', '')
                if not html:
                    continue
                parser = _TableParser()
                parser.feed(html)
                if parser.rows:
                    all_tables.append(parser.rows)
        except Exception as exc:
            logger.debug('PPStructure page failed: %s', exc)

    return all_tables


# ── Line item detection ───────────────────────────────────────────────────────

_HEADER_KEYWORDS = {
    'description': [
        'description', 'desc', 'item', 'details', 'product', 'service', 'particulars', 'name',
    ],
    'quantity':    ['qty', 'quantity', 'pcs', 'nos', 'units', 'hours', 'hrs'],
    'unit_price':  ['rate', 'unit', 'price', 'each', 'cost'],
    'amount':      ['amount', 'total', 'net', 'value', 'ext'],
}


def _match_header(cell: str, field: str) -> bool:
    cell_l = cell.lower().strip()
    return any(kw in cell_l for kw in _HEADER_KEYWORDS[field])


def _detect_line_items_pdfplumber(tables: list) -> list:
    """
    Find the table with an invoice-style header and extract structured line items.
    Returns a list of dicts with keys: description, quantity, unit_price, amount.
    """
    for table in tables:
        if not table or len(table) < 2:
            continue

        # Scan first 5 rows for a header row with ≥2 recognized column names
        header_row_idx = None
        col_map: dict[str, int] = {}
        for row_idx, row in enumerate(table[:5]):
            if not row:
                continue
            cells = [str(c or '').strip() for c in row]
            matches: dict[str, int] = {}
            for field in _HEADER_KEYWORDS:
                for col_idx, cell in enumerate(cells):
                    if _match_header(cell, field) and field not in matches:
                        matches[field] = col_idx
                        break
            if len(matches) >= 2:
                header_row_idx = row_idx
                col_map = matches
                break

        if header_row_idx is None:
            continue

        line_items: list[dict] = []
        for row in table[header_row_idx + 1:]:
            if not row or not any(row):
                continue
            item = {}
            for field, col_idx in col_map.items():
                if col_idx < len(row) and row[col_idx]:
                    item[field] = str(row[col_idx]).strip()
            # Accept rows that have at least a description or an amount
            if item.get('description') or item.get('amount'):
                line_items.append(item)

        if line_items:
            return line_items

    return []


def _detect_line_items_ocr(words: list) -> list:
    """
    Cluster OCR word bounding boxes into rows by Y-band proximity,
    detect the invoice table header row, then extract structured line items.

    Algorithm:
    1. Compute per-word bounding-box extents.
    2. Sort words by Y-center; group into rows within avg_height × 0.65 tolerance.
    3. Scan rows for one where ≥2 HEADER_KEYWORDS fields are found.
    4. Record the X-center of each matched header word as a column anchor.
    5. For each subsequent data row, assign each word to the nearest column anchor.
    """
    if not words:
        return []

    # Build per-word geometry
    word_data: list[dict] = []
    for w in words:
        box = w.get('box', [])
        if not box or len(box) < 4:
            continue
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        x_min, x_max = min(xs), max(xs)
        y_min, y_max = min(ys), max(ys)
        word_data.append({
            'text':     w['text'],
            'conf':     w.get('conf', 0.5),
            'x_min':    x_min,
            'x_max':    x_max,
            'x_center': (x_min + x_max) / 2,
            'y_center': (y_min + y_max) / 2,
            'height':   max(y_max - y_min, 1),
        })

    if not word_data:
        return []

    word_data.sort(key=lambda w: w['y_center'])
    avg_height = sum(w['height'] for w in word_data) / len(word_data)
    row_tolerance = avg_height * 0.65

    # Group into horizontal rows
    rows: list[list[dict]] = []
    current: list[dict] = [word_data[0]]
    for w in word_data[1:]:
        if abs(w['y_center'] - current[0]['y_center']) <= row_tolerance:
            current.append(w)
        else:
            rows.append(sorted(current, key=lambda x: x['x_min']))
            current = [w]
    rows.append(sorted(current, key=lambda x: x['x_min']))

    # Find header row
    header_row_idx: Optional[int] = None
    col_positions: dict[str, float] = {}

    for row_idx, row in enumerate(rows):
        candidate: dict[str, float] = {}
        for w in row:
            w_lower = w['text'].lower().strip()
            for field in _HEADER_KEYWORDS:
                if field not in candidate and any(kw in w_lower for kw in _HEADER_KEYWORDS[field]):
                    candidate[field] = w['x_center']
                    break
        if len(candidate) >= 2:
            header_row_idx = row_idx
            col_positions = candidate
            break

    if header_row_idx is None or not col_positions:
        return []

    # Extract data rows
    line_items: list[dict] = []
    for row in rows[header_row_idx + 1:]:
        if not row:
            continue
        item: dict[str, str] = {}
        for w in row:
            nearest = min(col_positions, key=lambda f: abs(col_positions[f] - w['x_center']))
            item[nearest] = (item.get(nearest, '') + ' ' + w['text']).strip()
        if item.get('description') or item.get('amount'):
            line_items.append(item)

    return line_items


def _extract_line_items_regex(text: str) -> list:
    """
    Fallback: regex heuristic looking for rows with 4 whitespace-separated fields
    (description, qty, unit-price, amount).
    """
    pattern = re.compile(
        r'^(.{5,50}?)\s{2,}([\d,]+\.?\d*)\s{2,}([\d,]+\.?\d*)\s{2,}([\d,]+\.?\d*)$',
        re.MULTILINE,
    )
    return [
        {
            'description': m.group(1).strip(),
            'quantity':    m.group(2),
            'unit_price':  m.group(3),
            'amount':      m.group(4),
        }
        for m in pattern.finditer(text)
    ]


# ── Field extraction ──────────────────────────────────────────────────────────

_FIELD_PATTERNS: dict[str, list[tuple[str, float]]] = {
    'invoice_number': [
        (
            r'(?:invoice|inv)(?:\s+(?:number|no\.?|num\.?|#)|[-#./:])'
            r'\s*:?\s*([A-Z0-9][-A-Z0-9/\\]{2,25})',
            0.92,
        ),
        (r'\b(INV[-/]?\d{3,12})\b', 0.88),
        (
            r'(?:invoice\s+id|bill\s+(?:no|number)|reference\s+(?:no|number))'
            r'[:\s#-]*([A-Z0-9\-\/]{3,25})',
            0.85,
        ),
        (r'(?:order|po)\s*(?:no|number|#)[:\s]*([A-Z0-9\-\/]{3,25})', 0.72),
        (r'(?:number|no\.?|num\.?|#|ref)[:\s]+([A-Z0-9\-\/]{4,20})', 0.65),
    ],
    'invoice_date': [
        (
            r'(?:invoice\s*date|date\s+of\s+invoice|issued)'
            r'[:\s]+(\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4})',
            0.92,
        ),
        (r'(?:invoice\s*date|issued?\s+date)[:\s]+(\w+\.?\s+\d{1,2},?\s*\d{4})', 0.88),
        (r'(?:invoice\s*date|bill\s*date|date)[:\s]+(\d{4}[/\-]\d{1,2}[/\-]\d{1,2})', 0.85),
        (r'date[:\s]+(\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4})', 0.72),
        (r'date[:\s]+(\w+\.?\s+\d{1,2},?\s*\d{4})', 0.70),
    ],
    'due_date': [
        (
            r'(?:due\s*date|payment\s+due(?:\s+date)?|pay\s+by|payable\s+by)'
            r'[:\s]+(\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4})',
            0.92,
        ),
        (r'(?:due\s*date|payment\s+due)[:\s]+(\w+\.?\s+\d{1,2},?\s*\d{4})', 0.88),
        (r'(?:due|net\s*\d+)[:\s]+(\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4})', 0.75),
        (r'due[:\s]+(\w+\.?\s+\d{1,2},?\s*\d{4})', 0.72),
    ],
    'vendor_name': [
        (
            r'(?:from|vendor|seller|supplier|bill(?:ed)?\s+from|company|billed?\s+by)'
            r'[:\s]+([A-Z][A-Za-z0-9 &.,\'-]{2,60})',
            0.88,
        ),
        (
            r'^([A-Z][A-Za-z0-9 &.,\'-]{2,50}'
            r'(?:\s+(?:Inc\.?|LLC\.?|Ltd\.?|Corp\.?|Co\.?|GmbH|PLC|Pty|SA|SAS|AG|BV)))'
            r'\s*$',
            0.78,
        ),
        (r'^([A-Z][A-Za-z0-9 &.,\'-]{5,60})\s*\n', 0.60),
    ],
    'total_amount': [
        (
            r'(?:total(?:\s+amount)?\s+due|amount\s+due|balance\s+due)'
            r'[:\s]*[£$€¥₹]?\s*([\d,]+\.?\d*)',
            0.94,
        ),
        (r'(?:grand\s+total|invoice\s+total)[:\s]*[£$€¥₹]?\s*([\d,]+\.?\d*)', 0.90),
        (r'total\s+(?:payable|owing)[:\s]*[£$€¥₹]?\s*([\d,]+\.?\d*)', 0.88),
        (r'(?:^|\s)total[:\s]+[£$€¥₹]?\s*([\d,]+\.?\d*)', 0.75),
        (r'(?:amount)[:\s]*[£$€¥₹]?\s*([\d,]+\.?\d*)$', 0.68),
    ],
    'subtotal': [
        (r'(?:subtotal|sub[-\s]?total)[:\s]*[£$€¥₹]?\s*([\d,]+\.?\d*)', 0.92),
        (r'(?:net\s+amount|amount\s+before\s+tax)[:\s]*[£$€¥₹]?\s*([\d,]+\.?\d*)', 0.85),
        (r'(?:net)[:\s]+[£$€¥₹]?\s*([\d,]+\.?\d*)', 0.72),
    ],
    'tax_amount': [
        (r'(?:tax|vat|gst|hst|pst|sales\s+tax)[^:\n]*:\s*[£$€¥₹]?\s*([\d,]+\.?\d*)', 0.90),
        (r'(?:tax|vat|gst)\s+amount[:\s]*[£$€¥₹]?\s*([\d,]+\.?\d*)', 0.88),
        (r'(?:tax|vat|gst)\s*\(?[\d.]+%?\)?[:\s]+[£$€¥₹]?\s*([\d,]+\.?\d*)', 0.85),
        (r'(?:tax|vat)[:\s]+[£$€¥₹]?\s*([\d,]+\.?\d*)', 0.78),
    ],
    'currency': [
        (
            r'\b(USD|EUR|GBP|JPY|CAD|AUD|CHF|CNY|INR|MXN|BRL|SGD|HKD|NZD'
            r'|SEK|NOK|DKK|PLN|ZAR|KRW|TRY)\b',
            0.96,
        ),
        (r'([£$€¥₹])', 0.82),
    ],
}

_CURRENCY_MAP = {'$': 'USD', '€': 'EUR', '£': 'GBP', '¥': 'JPY', '₹': 'INR'}


def _field_ocr_confidence(raw_value: str, words: list, base: float) -> float:
    """Mean PaddleOCR score for OCR words whose text appears in raw_value."""
    if not words:
        return base
    rv = raw_value.lower()
    scores = [w['conf'] for w in words if w.get('text') and w['text'].lower() in rv]
    return round(sum(scores) / len(scores), 4) if scores else base


def extract_fields(
    text: str,
    words: Optional[list] = None,
    pdfplumber_tables: Optional[list] = None,
    ppstructure_tables: Optional[list] = None,
) -> dict:
    """
    Extract invoice fields from OCR/pdfplumber text.

    Table detection priority (highest to lowest accuracy):
    1. pdfplumber_tables   — Path A: exact cell data from embedded PDF tables
    2. ppstructure_tables  — Paths B/C: PPStructure layout model → HTML → parsed cells
    3. _detect_line_items_ocr (words)  — Y-band clustering on OCR bounding boxes
    4. _extract_line_items_regex (text) — whitespace-separated regex fallback
    """
    results: dict = {}
    flags = re.IGNORECASE | re.MULTILINE

    # Scalar fields via multi-pattern regex
    for field_name, patterns in _FIELD_PATTERNS.items():
        for pattern, base_conf in patterns:
            m = re.search(pattern, text, flags)
            if m:
                raw = m.group(1).strip()
                if words is not None:
                    score = _field_ocr_confidence(raw, words, base_conf)
                else:
                    score = base_conf if len(raw) >= 2 else base_conf * 0.5
                results[field_name] = {
                    'raw_value': raw,
                    'confidence_score': round(score, 4),
                }
                break

    # Line item detection — cascade from highest to lowest fidelity
    items: list = []
    item_conf = 0.65
    if pdfplumber_tables is not None:
        items = _detect_line_items_pdfplumber(pdfplumber_tables)
        if items:
            item_conf = 0.90  # pdfplumber gives exact cell text
    if not items and ppstructure_tables is not None:
        items = _detect_line_items_pdfplumber(ppstructure_tables)  # same parser
        if items:
            item_conf = 0.80  # PPStructure table model
    if not items and words is not None:
        items = _detect_line_items_ocr(words)
        if items:
            item_conf = 0.70  # Y-band heuristic
    if not items:
        items = _extract_line_items_regex(text)
        if items:
            item_conf = 0.60

    if items:
        results['line_items'] = {
            'raw_value': json.dumps(items),
            'confidence_score': item_conf,
            'json_value': items,
        }

    return results


# ── Normalization ─────────────────────────────────────────────────────────────

_DATE_FORMATS = [
    '%m/%d/%Y', '%d/%m/%Y', '%Y-%m-%d',
    '%m-%d-%Y', '%d-%m-%Y',
    '%B %d, %Y', '%b %d, %Y',
    '%d %B %Y', '%d %b %Y',
    '%m/%d/%y', '%d/%m/%y',
    '%m.%d.%Y', '%d.%m.%Y',
]

_AMOUNT_FIELDS = frozenset({'subtotal', 'tax_amount', 'total_amount'})
_DATE_FIELDS   = frozenset({'invoice_date', 'due_date'})


def normalize_date(raw: str) -> Optional[str]:
    raw = raw.strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt).strftime('%Y-%m-%d')
        except ValueError:
            continue
    return None


def normalize_amount(raw: str) -> Optional[float]:
    """
    Parse monetary strings robustly:
    - Strips currency symbols (£ $ € ¥ ₹)
    - Distinguishes US format (1,234.56) from European (1.234,56)
    - Handles plain integers and simple decimals
    """
    if not raw:
        return None
    cleaned = re.sub(r'[£$€¥₹\s]', '', str(raw)).strip()
    if not cleaned:
        return None

    if ',' in cleaned and '.' in cleaned:
        # Whichever separator appears last is the decimal separator
        if cleaned.rfind(',') > cleaned.rfind('.'):
            # European: 1.234,56 → 1234.56
            cleaned = cleaned.replace('.', '').replace(',', '.')
        else:
            # US: 1,234.56 → 1234.56
            cleaned = cleaned.replace(',', '')
    elif ',' in cleaned:
        parts = cleaned.split(',')
        if len(parts) == 2 and len(parts[1]) <= 2:
            # European decimal: 1234,56
            cleaned = cleaned.replace(',', '.')
        else:
            # Thousands separator: 1,234
            cleaned = cleaned.replace(',', '')
    # Only period → leave as-is (standard decimal)

    try:
        return round(float(cleaned), 2)
    except ValueError:
        return None


def normalize_currency(raw: str) -> str:
    return _CURRENCY_MAP.get(raw, raw.upper())


def normalize_fields(extracted: dict) -> dict:
    result: dict = {}
    for field_name, data in extracted.items():
        raw = data.get('raw_value', '')

        if field_name in _DATE_FIELDS:
            norm = normalize_date(raw) or raw
        elif field_name in _AMOUNT_FIELDS:
            amount = normalize_amount(raw)
            norm = f'{amount:.2f}' if amount is not None else raw
        elif field_name == 'currency':
            norm = normalize_currency(raw)
        elif field_name == 'line_items':
            items = data.get('json_value', [])
            norm = json.dumps(items) if items else raw
        else:
            norm = raw

        result[field_name] = {**data, 'normalized_value': norm}
    return result


# ── Celery task ───────────────────────────────────────────────────────────────

def _backoff(task) -> int:
    return 60 * (2 ** task.request.retries)


@shared_task(bind=True, max_retries=3)
def process_invoice(self, invoice_id: int) -> dict:
    Invoice       = apps.get_model('invoices', 'Invoice')
    ExtractedField = apps.get_model('invoices', 'ExtractedField')
    ProcessingLog  = apps.get_model('invoices', 'ProcessingLog')

    def log(stage: str, message: str) -> None:
        ProcessingLog.objects.create(invoice_id=invoice_id, stage=stage, message=message)

    def fail(stage: str, exc: Exception) -> None:
        Invoice.objects.filter(pk=invoice_id).update(status=Invoice.STATUS_FAILED)
        try:
            log(stage, f'{type(exc).__name__}: {exc}')
        except Exception:
            pass

    # ── Stage 1: LOAD ─────────────────────────────────────────────────────────
    try:
        invoice = Invoice.objects.get(pk=invoice_id)
        invoice.status = Invoice.STATUS_PROCESSING
        invoice.save(update_fields=['status'])

        file_path = invoice.file.path
        ext = os.path.splitext(file_path)[1].lower()
        log('load', f'Loaded {ext} file: {os.path.basename(file_path)}')
    except Invoice.DoesNotExist:
        return {'error': f'Invoice {invoice_id} not found.'}
    except Exception as exc:
        fail('load', exc)
        raise self.retry(exc=exc, countdown=_backoff(self))

    # ── Stage 2: ROUTE & PREPROCESS ───────────────────────────────────────────
    try:
        ocr_text: Optional[str] = None
        words: list = []
        preprocessed: list = []
        pdfplumber_tables: list = []
        pp_tables: list = []
        extraction_method = Invoice.EXTRACTION_METHOD_OCR_PADDLE

        # Path A — digital PDF: try pdfplumber first
        if ext == '.pdf':
            pdf_text, pdfplumber_tables = _try_pdf_text(file_path)
            if pdf_text:
                ocr_text = pdf_text
                extraction_method = Invoice.EXTRACTION_METHOD_PDF_TEXT
                log('preprocess', (
                    f'Digital PDF — text extracted via pdfplumber; '
                    f'{len(pdfplumber_tables)} table(s) found; OCR skipped.'
                ))

        # Paths B & C — scanned PDF or image: load + PPStructure + preprocess
        if ocr_text is None:
            raw_images = _load_images(file_path)

            # Run PPStructure on the colour originals for table layout detection.
            # This happens before preprocessing because PPStructure's layout model
            # was trained on natural/colour images, not binarized ones.
            pp_tables = _ppstructure_tables(raw_images)
            log('preprocess', (
                f'PPStructure: {"found" if pp_tables else "no"} table(s) '
                f'({len(pp_tables)} region(s)).'
            ))

            preprocessed = [_preprocess(img) for img in raw_images]
            log('preprocess', (
                f'Preprocessed {len(preprocessed)} page(s): '
                'upscale → CLAHE → bilateral filter → adaptive binarization → deskew.'
            ))
    except Exception as exc:
        fail('preprocess', exc)
        raise self.retry(exc=exc, countdown=_backoff(self))

    # ── Stage 3: OCR (Paths B & C only) ──────────────────────────────────────
    try:
        if ocr_text is None:
            ocr_text, words = _run_ocr(preprocessed)
            log('ocr', f'PaddleOCR complete: {len(ocr_text)} chars, {len(words)} word boxes.')
        else:
            log('ocr', 'Skipped — digital PDF path.')
    except Exception as exc:
        fail('ocr', exc)
        raise self.retry(exc=exc, countdown=_backoff(self))

    # ── Stage 4: EXTRACT ──────────────────────────────────────────────────────
    try:
        is_pdf_text = extraction_method == Invoice.EXTRACTION_METHOD_PDF_TEXT
        extracted = extract_fields(
            ocr_text,
            words            = None if is_pdf_text else words,
            pdfplumber_tables= pdfplumber_tables if is_pdf_text else None,
            ppstructure_tables= None if is_pdf_text else pp_tables,
        )
        log('extract', f'Extracted {len(extracted)} field(s): {sorted(extracted)}')
    except Exception as exc:
        fail('extract', exc)
        raise self.retry(exc=exc, countdown=_backoff(self))

    # ── Stage 5: NORMALIZE ────────────────────────────────────────────────────
    try:
        normalized = normalize_fields(extracted)
        # Digital PDF fields are exact text — set confidence to 1.0 (except line_items)
        if extraction_method == Invoice.EXTRACTION_METHOD_PDF_TEXT:
            for fn, field_data in normalized.items():
                if fn != 'line_items':
                    field_data['confidence_score'] = 1.0
        log('normalize', f'Normalized {len(normalized)} field(s).')
    except Exception as exc:
        fail('normalize', exc)
        raise self.retry(exc=exc, countdown=_backoff(self))

    # ── Stage 6: SAVE ─────────────────────────────────────────────────────────
    try:
        from .models import EXTRACTABLE_FIELDS
        all_names = {name for name, _ in EXTRACTABLE_FIELDS}
        rows = []
        for field_name in all_names:
            data = normalized.get(field_name, {})
            rows.append(ExtractedField(
                invoice_id=invoice_id,
                field_name=field_name,
                raw_value=data.get('raw_value', ''),
                normalized_value=data.get('normalized_value', ''),
                json_value=data.get('json_value'),
                confidence_score=data.get('confidence_score', 0.0),
            ))
        ExtractedField.objects.bulk_create(rows, ignore_conflicts=True)

        invoice.status = Invoice.STATUS_COMPLETED
        invoice.processed_at = timezone.now()
        invoice.extraction_method = extraction_method
        invoice.save(update_fields=['status', 'processed_at', 'extraction_method'])
        log('save', (
            f'Saved {len(rows)} field(s). Method: {extraction_method}. Processing complete.'
        ))
    except Exception as exc:
        fail('save', exc)
        raise self.retry(exc=exc, countdown=_backoff(self))

    return {
        'invoice_id':        invoice_id,
        'status':            Invoice.STATUS_COMPLETED,
        'fields_extracted':  len(normalized),
        'extraction_method': extraction_method,
    }
