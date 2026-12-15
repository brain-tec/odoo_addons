# (C) 2025 Smile (<http://www.smile.fr>)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from unittest.mock import patch

from odoo.addons.smile_decimal_precision.models.fields import is_price
from odoo.addons.smile_decimal_precision.report.ir_qweb import (
    _PRICE_CURRENCIES,
)
from odoo.tests import TransactionCase, tagged
from odoo.tools.misc import get_lang


def localized(env, number):
    """ Expected QWeb output in the language of the test database. """
    lang = env['res.lang'].browse(get_lang(env).id)
    return number.replace('.', lang.decimal_point)


class TestDisplayDigits(TransactionCase):
    """ Display digits applied to a float field using a named precision. """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.dp = cls.env['decimal.precision'].create({
            'name': 'Smile Test Precision',
            'digits': 5,
            'display_digits': 3,
        })
        cls.currency = cls.env['res.currency'].create({
            'name': 'ZZT',
            'symbol': 'T€',
            'rounding': 0.01,
            'decimal_places': 2,
        })

    def setUp(self):
        super().setUp()
        # No float field of base uses a named precision: make the module's
        # own field use one for the duration of each test.
        # (not a class attribute: a Field would act as a descriptor there)
        self.field = self.env['res.currency']._fields['display_rounding']
        patcher = patch.object(self.field, '_digits', 'Smile Test Precision')
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_10_computation_digits_unchanged(self):
        """
            Expected:
                - get_digits keeps returning the computation digits (5)
        """
        self.assertEqual(self.field.get_digits(self.env), (16, 5))

    def test_11_get_description_display_digits(self):
        """
            Expected:
                - The field description sent to the web client contains the
                  display digits (3), with or without attribute filter
                - The digits are not added when they are not requested
        """
        self.assertEqual(
            self.field.get_description(self.env)['digits'], (16, 3))
        self.assertEqual(
            self.field.get_description(self.env, ['digits']), {
                'digits': (16, 3)})
        self.assertNotIn(
            'digits', self.field.get_description(self.env, ['string']))
        # What the web client receives
        desc = self.env['res.currency'].fields_get(
            ['display_rounding'], ['digits'])
        self.assertEqual(desc['display_rounding']['digits'], (16, 3))

    def test_12_display_digits_cache_invalidated(self):
        """
            Test:
                - Change display_digits after a first read
            Expected:
                - The new value is returned (cache invalidated on write)
        """
        dp_model = self.env['decimal.precision']
        self.assertEqual(
            dp_model.display_precision_get('Smile Test Precision'), 3)
        self.dp.display_digits = 4
        self.assertEqual(
            dp_model.display_precision_get('Smile Test Precision'), 4)
        self.assertEqual(
            self.field.get_description(self.env)['digits'], (16, 4))

    def test_13_qweb_report_display_digits(self):
        """
            Test:
                - Render the field in a QWeb report
            Expected:
                - The value is rounded to the display digits (3)
                - An explicit precision option still wins
        """
        self.currency.display_rounding = 1.23456
        converter = self.env['ir.qweb.field.float']
        self.assertEqual(
            str(converter.record_to_html(
                self.currency, 'display_rounding', {})),
            localized(self.env, '1.235'))
        self.assertEqual(
            str(converter.record_to_html(
                self.currency, 'display_rounding', {'precision': 1})),
            localized(self.env, '1.2'))


class TestQwebDisplay(TransactionCase):
    """ QWeb widgets not reading the digits from a field. """

    def test_18_decimal_precision_option(self):
        """
            Expected:
                - t-options decimal_precision uses the display digits
        """
        self.env['decimal.precision'].create(
            {'name': 'Smile Test Option', 'digits': 5, 'display_digits': 2})
        self.assertEqual(
            str(self.env['ir.qweb.field.float'].value_to_html(
                1.23456, {'decimal_precision': 'Smile Test Option'})),
            localized(self.env, '1.23'))

    def test_19_monetary_display_rounding(self):
        """
            Expected:
                - The amount is displayed with the display decimals
                - The currency rounding used by computations is unchanged
        """
        currency = self.env['res.currency'].create({
            'name': 'ZZM', 'symbol': 'M', 'rounding': 0.01,
            'decimal_places': 2,
        })
        converter = self.env['ir.qweb.field.monetary']
        for display_rounding, expected in [
                (0, '10.12'), (0.001, '10.123'), (1, '10')]:
            currency.display_rounding = display_rounding
            html = str(converter.value_to_html(
                10.1234, {'display_currency': currency}))
            self.assertIn(
                '>%s<' % localized(self.env, expected), html)
            self.assertEqual(currency.round(10.1234), 10.12)

    def test_20_monetary_display_rounding_zero(self):
        """
            Expected:
                - A small amount is not zeroed with more display decimals
                - A small negative amount is not displayed as -0
                - A converted amount uses the display decimals
        """
        currency = self.env['res.currency'].create({
            'name': 'ZZM', 'symbol': 'M', 'rounding': 0.01,
            'decimal_places': 2,
        })
        converter = self.env['ir.qweb.field.monetary']
        for display_rounding, value, extra, expected in [
                (0.001, 0.004, {}, '0.004'),
                (1, -0.3, {}, '0'),
                (0.001, 10.1234, {'from_currency': currency}, '10.123')]:
            currency.display_rounding = display_rounding
            html = str(converter.value_to_html(
                value, dict(extra, display_currency=currency)))
            self.assertIn('>%s<' % localized(self.env, expected), html)

    def test_20b_monetary_display_rounding_keeps_cash_rounding(self):
        """
            Expected (currency rounding 0.05):
                - The amount is rounded as by the currency, also converted
                - More display decimals than the currency ones show the value
        """
        currency = self.env['res.currency'].create(
            {'name': 'ZZM', 'symbol': 'M', 'rounding': 0.05})
        converter = self.env['ir.qweb.field.monetary']
        for display_rounding, value, extra, expected in [
                (0.05, 10.0312, {}, '10.05'),
                (0.05, 10.0312, {'from_currency': currency}, '10.05'),
                (0.05, -0.01, {}, '0.00'),
                (0.001, 10.0312, {}, '10.031')]:
            currency.display_rounding = display_rounding
            html = str(converter.value_to_html(
                value, dict(extra, display_currency=currency)))
            self.assertIn('>%s<' % localized(self.env, expected), html)

    def test_20c_monetary_amount_rounded_once(self):
        """
            Expected (no cash rounding, fewer display decimals):
                - An unrounded amount is rounded once: 10.4999 is not 11
        """
        currency = self.env['res.currency'].create(
            {'name': 'ZZM', 'symbol': 'M', 'rounding': 0.01,
             'display_rounding': 1})
        html = str(self.env['ir.qweb.field.monetary'].value_to_html(
            10.4999, {'display_currency': currency}))
        self.assertIn('>%s<' % localized(self.env, '10'), html)


class TestMonetaryPrice(TransactionCase):
    """ Price field printed with the monetary widget, like on the portal. """

    def _set_product_price(self, digits, display_digits):
        precision = self.env['decimal.precision']
        dp = precision.search([('name', '=', 'Product Price')]) \
            or precision.create({'name': 'Product Price'})
        dp.write({'digits': digits, 'display_digits': display_digits})

    def _render_price(self, digits, display_digits, rounding, value,
                      widget='monetary', display_rounding=0,
                      from_currency=False, options=None):
        """ Print a value of a 'Product Price' field. """
        self._set_product_price(digits, display_digits)
        currency = self.env['res.currency'].create({
            'name': 'ZZM', 'symbol': 'M', 'rounding': rounding,
            'display_rounding': display_rounding,
        })
        record = self.env['res.currency'].create(
            {'name': 'ZZR', 'symbol': 'R', 'display_rounding': value})
        field = self.env['res.currency']._fields['display_rounding']
        with patch.object(field, '_min_display_digits', 'Product Price'), \
                patch.object(field, '_digits', False):
            options = dict(options or {}, display_currency=currency)
            if from_currency:
                options['from_currency'] = currency
            html = str(self.env['ir.qweb.field.' + widget].record_to_html(
                record, 'display_rounding', options))
        currency.unlink()
        record.unlink()
        return html

    def _assert_price(self, expected, html):
        number = localized(self.env, expected)
        if '<span' in html:
            self.assertIn('>%s<' % number, html)
        else:
            self.assertEqual(html, number)

    def test_21_monetary_widget_on_price(self):
        """
            Expected:
                - The decimals follow the decimal precision, not the currency
                - The cents of the currency are never dropped
        """
        self._assert_price('0.1235', self._render_price(5, 4, 0.01, 0.123456))
        self._assert_price('0.12', self._render_price(5, 1, 0.01, 0.123456))

    def test_22_monetary_price_more_than_6_decimals(self):
        self._assert_price(
            '0.123456', self._render_price(8, 8, 0.01, 0.123456))

    def test_23_price_currency_without_decimals(self):
        """ A default precision (2 / 2) adds no decimals. """
        for widget in ('monetary', 'float'):
            self._assert_price('100', self._render_price(
                2, 2, 1.0, 100, widget=widget))

    def test_24_product_price_option_keeps_cents(self):
        self._set_product_price(2, 0)
        self.env.company.currency_id.rounding = 0.01
        self.assertEqual(
            str(self.env['ir.qweb.field.float'].value_to_html(
                34.56, {'decimal_precision': 'Product Price'})),
            localized(self.env, '34.56'))

    def test_25_price_keeps_its_decimals(self):
        """ As in the web client, the decimals of a price are not hidden. """
        for widget in ('monetary', 'float'):
            self._assert_price('0.12345', self._render_price(
                2, 2, 0.01, 0.12345, widget=widget))

    def test_27_cap_keeps_currency_decimals(self):
        """ Even if the currency has more decimals than computed. """
        for widget in ('monetary', 'float'):
            self._assert_price('10.500', self._render_price(
                2, 0, 0.001, 10.5, widget=widget))

    def test_28_display_rounding_does_not_hide_price(self):
        self._assert_price('10.60', self._render_price(
            3, 2, 0.01, 10.6, display_rounding=1))

    def test_30_price_not_cash_rounded(self):
        self._assert_price(
            '10.03', self._render_price(2, 2, 0.05, 10.03))

    def test_32_price_from_same_currency(self):
        """ No conversion: the decimals of the price are not hidden. """
        self._assert_price('0.12345', self._render_price(
            2, 2, 0.01, 0.12345, from_currency=True))

    def test_33_large_price_without_float_noise(self):
        self._set_product_price(2, 2)
        currency = self.env.company.currency_id
        currency.rounding = 0.01
        self.assertEqual(
            self.env['decimal.precision']._get_price_decimals(
                12345678901.23, currency), 2)

    def test_36_template_minimum_decimals(self):
        """ A min_precision asked by a template is kept. """
        for options in (
                {'min_precision': 4},
                {'min_precision': 4, 'decimal_precision': 'Product Price'}):
            self._assert_price('10.0000', self._render_price(
                2, 2, 0.01, 10, widget='float', options=options))

    def test_37_price_field_description(self):
        """ The web client is told which fields are prices, however they are
        declared. """
        field = self.env['res.currency']._fields['display_rounding']
        for attribute in ('_digits', '_min_display_digits'):
            for display_digits, capped in ((0, True), (4, False)):
                self._set_product_price(3, display_digits)
                with patch.object(field, '_digits', False), \
                        patch.object(field, attribute, 'Product Price'):
                    desc = field.get_description(self.env, ['digits'])
                self.assertEqual(desc['price_display_digits'], display_digits)
                self.assertEqual(desc['price_digits_capped'], capped)
        self.assertNotIn(
            'price_display_digits', field.get_description(self.env))

    def test_29_price_reference(self):
        """ A computed price has the decimals of its reference. """
        self._set_product_price(2, 2)
        self.env.company.currency_id.rounding = 0.01
        self.assertEqual(
            str(self.env['ir.qweb.field.float'].value_to_html(
                0.111105, {'decimal_precision': 'Product Price',
                           'price_reference': 0.12345})),
            localized(self.env, '0.11111'))

    def test_26_both_portal_prices_same_decimals(self):
        """
            Expected:
                - With a 3 decimals currency, the unit price (monetary) and the
                  discounted price (decimal_precision option) match
        """
        self._set_product_price(2, 2)
        self.env.company.currency_id.rounding = 0.001
        self.assertEqual(
            str(self.env['ir.qweb.field.float'].value_to_html(
                9.0, {'decimal_precision': 'Product Price'})),
            localized(self.env, '9.000'))
        html = self._render_price(2, 2, 0.001, 10)
        self.assertIn('>%s<' % localized(self.env, '10.000'), html)


@tagged('post_install', '-at_install')
class TestPriceFields(TransactionCase):
    """ Real price fields, once product is loaded. """

    def test_31_cost_currency(self):
        """ The cost of a product uses its cost currency. """
        if 'product.template' not in self.env:
            self.skipTest("product module not installed")
        currency = self.env['res.currency'].create(
            {'name': 'ZZC', 'symbol': 'C', 'rounding': 0.001})
        company = self.env['res.company'].create(
            {'name': 'Smile Cost Company', 'currency_id': currency.id})
        # Without company: sales price in the main currency, cost in the
        # currency of the current company
        product = self.env['product.template'].create(
            {'name': 'Smile Cost'}).with_company(company)
        converter = self.env['ir.qweb.field.float']
        self.assertEqual(
            converter._get_price_currency(product, 'standard_price'),
            currency)
        self.assertNotEqual(
            converter._get_price_currency(product, 'list_price'), currency)

    def test_35_price_not_in_record_currency(self):
        """ Expense unit prices are in the company currency, agreement ones
        in the currency of the agreement. """
        currency = self.env['res.currency'].create(
            {'name': 'ZZX', 'symbol': 'X', 'rounding': 0.001})
        converter = self.env['ir.qweb.field.float']
        for (model, field_name), path in _PRICE_CURRENCIES.items():
            if model in self.env:
                self.assertIn(field_name, self.env[model]._fields)
                self.assertIn(path.split('.')[0], self.env[model]._fields)
        if 'hr.expense' in self.env:
            expense = self.env['hr.expense'].new(
                {'company_id': self.env.company.id,
                 'currency_id': currency.id})
            self.assertEqual(
                converter._get_price_currency(expense, 'price_unit').id,
                self.env.company.currency_id.id)
        if 'purchase.requisition' in self.env:
            agreement = self.env['purchase.requisition'].new(
                {'currency_id': currency.id})
            line = self.env['purchase.requisition.line'].new(
                {'requisition_id': agreement})
            self.assertEqual(
                converter._get_price_currency(line, 'price_unit').name, 'ZZX')

    def test_34_related_price_field(self):
        """ A related price (variant sales price) is also a price. """
        if 'product.product' not in self.env:
            self.skipTest("product module not installed")
        self.assertTrue(is_price(
            self.env['product.product']._fields['list_price']))


class TestMinDisplayDigits(TransactionCase):
    """ Display digits applied to a float field using
    min_display_digits='...' (like Product Price since Odoo 18), without
    depending on product. """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.dp = cls.env['decimal.precision'].create({
            'name': 'Smile Test Price',
            'digits': 5,
            'display_digits': 3,
        })
        cls.currency = cls.env['res.currency'].create({
            'name': 'ZZP',
            'symbol': 'P€',
            'rounding': 0.01,
            'decimal_places': 2,
        })

    def setUp(self):
        super().setUp()
        # Same definition as list_price: digits=False, named minimum
        self.field = self.env['res.currency']._fields['display_rounding']
        for attr, value in (('_digits', False),
                            ('_min_display_digits', 'Smile Test Price')):
            patcher = patch.object(self.field, attr, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def _description(self):
        return self.env['res.currency'].fields_get(
            ['display_rounding'], ['digits', 'min_display_digits'],
        )['display_rounding']

    def _render(self):
        return str(self.env['ir.qweb.field.float'].record_to_html(
            self.currency, 'display_rounding', {}))

    def test_15_display_lower_than_digits(self):
        """
            Expected (5 / 3):
                - Computation not rounded (get_digits stays False)
                - Displayed with 3 decimals, in the web client and in QWeb
        """
        self.assertFalse(self.field.get_digits(self.env))
        desc = self._description()
        self.assertEqual(desc['digits'], (16, 3))
        self.assertEqual(desc['min_display_digits'], 3)
        self.currency.display_rounding = 12.34567
        self.assertEqual(self.currency.display_rounding, 12.34567)
        self.assertEqual(
            self._render(),
            localized(self.env, '12.346'))

    def test_16_display_equal_to_digits_is_native(self):
        """
            Expected (2 / 2): native behavior, no maximum, minimum 2
        """
        self.dp.write({'digits': 2, 'display_digits': 2})
        desc = self._description()
        self.assertFalse(desc['digits'])
        self.assertEqual(desc['min_display_digits'], 2)

    def test_17_display_greater_than_digits(self):
        """
            Expected (3 / 5): no maximum, minimum raised to 5
        """
        self.dp.write({'digits': 3, 'display_digits': 5})
        desc = self._description()
        self.assertFalse(desc['digits'])
        self.assertEqual(desc['min_display_digits'], 5)
        self.currency.display_rounding = 12.3
        self.assertEqual(
            self._render(),
            localized(self.env, '12.30000'))

    def test_17b_display_digits_6_at_most(self):
        """
            Expected:
                - The web client gets 6 decimals at most: beyond, it pads
                  the rounded value with zeros
        """
        self.dp.write({'digits': 2, 'display_digits': 8})
        self.assertEqual(self._description()['min_display_digits'], 6)
        self.dp.write({'digits': 8, 'display_digits': 7})
        desc = self._description()
        self.assertEqual(desc['digits'], (16, 6))
        self.assertEqual(desc['min_display_digits'], 6)


@tagged('post_install', '-at_install')
class TestProductPriceDisplayDigits(TransactionCase):
    """ Product Price (min_display_digits) integration test when product is
    installed. """

    def test_14_product_price_min_display_digits(self):
        """
            Check real product price fields when product is installed:
                - Product Price = 5 / 3 -> digits=(16, 3), min_display_digits=3
                - Product Price = 2 / 2 -> native behavior (digits is False)
        """
        if 'product.template' not in self.env:
            self.skipTest("product module not installed")
        dp = self.env['decimal.precision'].search(
            [('name', '=', 'Product Price')], limit=1)
        self.assertTrue(dp)

        dp.write({'digits': 5, 'display_digits': 3})
        desc = self.env['product.template'].fields_get(
            ['list_price', 'standard_price'],
            ['digits', 'min_display_digits'],
        )
        self.assertEqual(desc['list_price']['digits'], (16, 3))
        self.assertEqual(desc['list_price']['min_display_digits'], 3)
        self.assertEqual(desc['standard_price']['digits'], (16, 3))
        self.assertEqual(desc['standard_price']['min_display_digits'], 3)

        dp.write({'digits': 2, 'display_digits': 2})
        desc = self.env['product.template'].fields_get(
            ['list_price'], ['digits', 'min_display_digits'])
        self.assertFalse(desc['list_price']['digits'])
        self.assertEqual(desc['list_price']['min_display_digits'], 2)
