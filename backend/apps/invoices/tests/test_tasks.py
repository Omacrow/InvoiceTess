from django.test import TestCase

from apps.invoices.tasks import (
    extract_fields,
    normalize_amount,
    normalize_currency,
    normalize_date,
    normalize_fields,
)

# ── OCR text fixtures ─────────────────────────────────────────────────────────

STANDARD_INVOICE = """\
INVOICE

Acme Corporation
123 Business Ave, New York, NY 10001

Invoice Number: INV-2024-0042
Invoice Date: 01/15/2024
Due Date: 02/15/2024

Description                  Qty    Unit Price    Amount
Web Development Services     10     150.00        1500.00
Design Consultation          5      200.00        1000.00

Subtotal:    2500.00
Tax (10%):   250.00
Total Due:   2750.00

Currency: USD
"""

EURO_INVOICE = """\
RECHNUNG / INVOICE

From: Berlin GmbH
Invoice No: RE-2024-001
Invoice Date: 15/01/2024
Due Date: 14/02/2024

Subtotal: 1000.00
VAT: 190.00
Total Due: 1190.00

Currency: EUR
"""

SYMBOL_CURRENCY_INVOICE = """\
Invoice Number: INV-999
Invoice Date: 03/10/2024
Total Due: $4,320.50
Subtotal: $4,000.00
Tax: $320.50
"""

NO_TAX_INVOICE = """\
Invoice Number: INV-001
Invoice Date: 01/15/2024
Subtotal: 500.00
Total Due: 500.00
"""


# ── normalize_date ────────────────────────────────────────────────────────────

class NormalizeDateTests(TestCase):

    def test_us_slash_format(self):
        self.assertEqual(normalize_date('01/15/2024'), '2024-01-15')

    def test_eu_slash_format_unambiguous(self):
        # Day=15 makes MM/DD impossible, so DD/MM/YYYY is used.
        self.assertEqual(normalize_date('15/01/2024'), '2024-01-15')

    def test_iso_passthrough(self):
        self.assertEqual(normalize_date('2024-01-15'), '2024-01-15')

    def test_hyphen_us_format(self):
        self.assertEqual(normalize_date('01-15-2024'), '2024-01-15')

    def test_long_month_name(self):
        self.assertEqual(normalize_date('January 15, 2024'), '2024-01-15')

    def test_abbreviated_month(self):
        self.assertEqual(normalize_date('Jan 15, 2024'), '2024-01-15')

    def test_day_month_year_long(self):
        self.assertEqual(normalize_date('15 January 2024'), '2024-01-15')

    def test_day_month_year_abbrev(self):
        self.assertEqual(normalize_date('15 Jan 2024'), '2024-01-15')

    def test_two_digit_year(self):
        self.assertEqual(normalize_date('01/15/24'), '2024-01-15')

    def test_strips_surrounding_whitespace(self):
        self.assertEqual(normalize_date('  01/15/2024  '), '2024-01-15')

    def test_invalid_text_returns_none(self):
        self.assertIsNone(normalize_date('not a date'))

    def test_empty_string_returns_none(self):
        self.assertIsNone(normalize_date(''))

    def test_partial_date_returns_none(self):
        self.assertIsNone(normalize_date('01/2024'))


# ── normalize_amount ──────────────────────────────────────────────────────────

class NormalizeAmountTests(TestCase):

    def test_plain_integer(self):
        self.assertEqual(normalize_amount('500'), 500.0)

    def test_decimal_amount(self):
        self.assertAlmostEqual(normalize_amount('1234.56'), 1234.56)

    def test_comma_thousands_separator(self):
        self.assertAlmostEqual(normalize_amount('1,234.56'), 1234.56)

    def test_dollar_sign_stripped(self):
        self.assertAlmostEqual(normalize_amount('$2,750.00'), 2750.0)

    def test_euro_sign_stripped(self):
        self.assertAlmostEqual(normalize_amount('€1,190.00'), 1190.0)

    def test_large_amount_with_commas(self):
        self.assertAlmostEqual(normalize_amount('100,000.00'), 100000.0)

    def test_zero(self):
        self.assertEqual(normalize_amount('0.00'), 0.0)

    def test_zero_plain(self):
        self.assertEqual(normalize_amount('0'), 0.0)

    def test_invalid_text_returns_none(self):
        self.assertIsNone(normalize_amount('N/A'))

    def test_empty_string_returns_none(self):
        self.assertIsNone(normalize_amount(''))

    def test_symbol_only_returns_none(self):
        self.assertIsNone(normalize_amount('$'))

    def test_multiple_decimal_points_returns_none(self):
        self.assertIsNone(normalize_amount('1.2.3'))


# ── normalize_currency ────────────────────────────────────────────────────────

class NormalizeCurrencyTests(TestCase):

    def test_dollar_symbol(self):
        self.assertEqual(normalize_currency('$'), 'USD')

    def test_euro_symbol(self):
        self.assertEqual(normalize_currency('€'), 'EUR')

    def test_pound_symbol(self):
        self.assertEqual(normalize_currency('£'), 'GBP')

    def test_yen_symbol(self):
        self.assertEqual(normalize_currency('¥'), 'JPY')

    def test_rupee_symbol(self):
        self.assertEqual(normalize_currency('₹'), 'INR')

    def test_iso_code_passthrough(self):
        self.assertEqual(normalize_currency('USD'), 'USD')

    def test_iso_code_passthrough_eur(self):
        self.assertEqual(normalize_currency('EUR'), 'EUR')

    def test_lowercase_code_uppercased(self):
        self.assertEqual(normalize_currency('eur'), 'EUR')

    def test_unknown_code_uppercased(self):
        self.assertEqual(normalize_currency('xyz'), 'XYZ')


# ── extract_fields ────────────────────────────────────────────────────────────

class ExtractFieldsStandardTests(TestCase):

    def setUp(self):
        self.result = extract_fields(STANDARD_INVOICE)

    def test_extracts_invoice_number(self):
        self.assertIn('invoice_number', self.result)
        self.assertIn('INV', self.result['invoice_number']['raw_value'].upper())

    def test_invoice_number_value(self):
        raw = self.result['invoice_number']['raw_value']
        self.assertRegex(raw, r'INV', msg='Expected INV prefix in invoice number')

    def test_extracts_invoice_date(self):
        self.assertIn('invoice_date', self.result)

    def test_invoice_date_contains_year(self):
        self.assertIn('2024', self.result['invoice_date']['raw_value'])

    def test_extracts_due_date(self):
        self.assertIn('due_date', self.result)
        self.assertIn('2024', self.result['due_date']['raw_value'])

    def test_extracts_total_amount(self):
        self.assertIn('total_amount', self.result)
        raw = self.result['total_amount']['raw_value'].replace(',', '')
        self.assertIn('2750', raw)

    def test_extracts_subtotal(self):
        self.assertIn('subtotal', self.result)
        raw = self.result['subtotal']['raw_value'].replace(',', '')
        self.assertIn('2500', raw)

    def test_extracts_tax_amount(self):
        self.assertIn('tax_amount', self.result)
        self.assertIn('250', self.result['tax_amount']['raw_value'])

    def test_extracts_currency_code(self):
        self.assertIn('currency', self.result)
        self.assertEqual(self.result['currency']['raw_value'], 'USD')

    def test_all_confidence_scores_in_range(self):
        for field_name, data in self.result.items():
            score = data['confidence_score']
            self.assertGreaterEqual(score, 0.0, f'{field_name} score < 0')
            self.assertLessEqual(score, 1.0, f'{field_name} score > 1')

    def test_no_raw_value_is_empty_for_found_fields(self):
        for field_name, data in self.result.items():
            if field_name != 'line_items':
                self.assertTrue(data['raw_value'], f'{field_name} has empty raw_value')


class ExtractFieldsVariantTests(TestCase):

    def test_euro_invoice_currency_code(self):
        result = extract_fields(EURO_INVOICE)
        self.assertIn('currency', result)
        self.assertEqual(result['currency']['raw_value'], 'EUR')

    def test_dollar_symbol_matched_as_currency(self):
        result = extract_fields(SYMBOL_CURRENCY_INVOICE)
        self.assertIn('currency', result)

    def test_no_tax_field_when_absent(self):
        result = extract_fields(NO_TAX_INVOICE)
        self.assertNotIn('tax_amount', result)

    def test_empty_text_returns_empty_dict(self):
        self.assertEqual(extract_fields(''), {})

    def test_whitespace_only_returns_empty_dict(self):
        self.assertEqual(extract_fields('   \n   \t  '), {})

    def test_result_is_dict(self):
        result = extract_fields(STANDARD_INVOICE)
        self.assertIsInstance(result, dict)

    def test_each_entry_has_required_keys(self):
        result = extract_fields(STANDARD_INVOICE)
        for field_name, data in result.items():
            self.assertIn('raw_value', data, f'{field_name} missing raw_value')
            self.assertIn('confidence_score', data, f'{field_name} missing confidence_score')


class ExtractLineItemsTests(TestCase):

    LINE_ITEMS_TEXT = (
        "Description                     Qty    Unit Price    Amount\n"
        "Widget Assembly                  10     25.00         250.00\n"
        "Support Contract                  1    500.00         500.00\n"
    )

    def test_line_items_extracted_when_present(self):
        result = extract_fields(self.LINE_ITEMS_TEXT)
        self.assertIn('line_items', result)

    def test_line_items_json_value_is_list(self):
        result = extract_fields(self.LINE_ITEMS_TEXT)
        if 'line_items' in result:
            self.assertIsInstance(result['line_items']['json_value'], list)

    def test_line_items_have_description_key(self):
        result = extract_fields(self.LINE_ITEMS_TEXT)
        if 'line_items' in result:
            for item in result['line_items']['json_value']:
                self.assertIn('description', item)

    def test_no_line_items_key_when_absent(self):
        result = extract_fields("Invoice Number: INV-001\nTotal: 100.00")
        self.assertNotIn('line_items', result)


# ── normalize_fields (integration) ───────────────────────────────────────────

class NormalizeFieldsTests(TestCase):

    def test_invoice_date_converted_to_iso(self):
        extracted = {'invoice_date': {'raw_value': '01/15/2024', 'confidence_score': 0.9}}
        result = normalize_fields(extracted)
        self.assertEqual(result['invoice_date']['normalized_value'], '2024-01-15')

    def test_due_date_converted_to_iso(self):
        extracted = {'due_date': {'raw_value': '02/15/2024', 'confidence_score': 0.9}}
        result = normalize_fields(extracted)
        self.assertEqual(result['due_date']['normalized_value'], '2024-02-15')

    def test_total_amount_normalized_to_float_string(self):
        extracted = {'total_amount': {'raw_value': '2,750.00', 'confidence_score': 0.92}}
        result = normalize_fields(extracted)
        self.assertAlmostEqual(float(result['total_amount']['normalized_value']), 2750.0)

    def test_subtotal_normalized(self):
        extracted = {'subtotal': {'raw_value': '2,500.00', 'confidence_score': 0.90}}
        result = normalize_fields(extracted)
        self.assertAlmostEqual(float(result['subtotal']['normalized_value']), 2500.0)

    def test_tax_amount_normalized(self):
        extracted = {'tax_amount': {'raw_value': '250.00', 'confidence_score': 0.88}}
        result = normalize_fields(extracted)
        self.assertAlmostEqual(float(result['tax_amount']['normalized_value']), 250.0)

    def test_currency_symbol_mapped_to_code(self):
        extracted = {'currency': {'raw_value': '$', 'confidence_score': 0.80}}
        result = normalize_fields(extracted)
        self.assertEqual(result['currency']['normalized_value'], 'USD')

    def test_currency_iso_code_passthrough(self):
        extracted = {'currency': {'raw_value': 'EUR', 'confidence_score': 0.95}}
        result = normalize_fields(extracted)
        self.assertEqual(result['currency']['normalized_value'], 'EUR')

    def test_unparseable_date_falls_back_to_raw(self):
        extracted = {'invoice_date': {'raw_value': 'unknown date', 'confidence_score': 0.4}}
        result = normalize_fields(extracted)
        self.assertEqual(result['invoice_date']['normalized_value'], 'unknown date')

    def test_non_date_non_amount_field_kept_as_raw(self):
        extracted = {'invoice_number': {'raw_value': 'INV-2024-0042', 'confidence_score': 0.9}}
        result = normalize_fields(extracted)
        self.assertEqual(result['invoice_number']['normalized_value'], 'INV-2024-0042')

    def test_original_raw_value_preserved(self):
        extracted = {'invoice_number': {'raw_value': 'INV-001', 'confidence_score': 0.9}}
        result = normalize_fields(extracted)
        self.assertEqual(result['invoice_number']['raw_value'], 'INV-001')

    def test_original_confidence_preserved(self):
        extracted = {'total_amount': {'raw_value': '500.00', 'confidence_score': 0.88}}
        result = normalize_fields(extracted)
        self.assertAlmostEqual(result['total_amount']['confidence_score'], 0.88)

    def test_empty_extracted_returns_empty(self):
        self.assertEqual(normalize_fields({}), {})

    def test_pipeline_dates_are_iso_format(self):
        extracted = extract_fields(STANDARD_INVOICE)
        normalized = normalize_fields(extracted)
        for field in ('invoice_date', 'due_date'):
            if field in normalized:
                nv = normalized[field]['normalized_value']
                self.assertRegex(nv, r'^\d{4}-\d{2}-\d{2}$', f'{field} not ISO format')

    def test_pipeline_total_amount_parseable_as_float(self):
        extracted = extract_fields(STANDARD_INVOICE)
        normalized = normalize_fields(extracted)
        if 'total_amount' in normalized:
            nv = normalized['total_amount']['normalized_value']
            self.assertAlmostEqual(float(nv), 2750.0)
