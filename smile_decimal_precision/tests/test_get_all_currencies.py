# (C) 2025 Smile (<http://www.smile.fr>)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.addons.base.models.res_currency import (
    ResCurrency as BaseResCurrency,
)
from odoo.tests import TransactionCase


class TestGetAllCurrencies(TransactionCase):

    def setUp(self):
        super().setUp()
        self.currency_model = self.env['res.currency']

    def test_06_get_all_currencies(self):
        """
            Test currency information in get_all_currencies method.

            Prerequisites:
                - Create a test currency with display_rounding=0.001
            Test:
                - Call get_all_currencies on res.currency
                - Check if the created currency is in the returned dictionary
                - Verify the digits precision value
            Expected:
                - The created currency should be in the returned currencies
                - The digit precision should be 3 (from display_rounding)
                - The other currency information should be kept
        """
        currency = self.currency_model.create({
            'name': 'ZZT',
            'symbol': 'T€',
            'rounding': 0.01,
            'decimal_places': 2,
            'display_rounding': 0.001,
        })
        currencies = self.currency_model.get_all_currencies()
        self.assertIn(currency.id, currencies)
        self.assertEqual(currencies[currency.id]['digits'][1], 3)
        self.assertEqual(currencies[currency.id]['symbol'], 'T€')
        self.assertEqual(currencies[currency.id]['name'], 'ZZT')

    def test_06b_get_all_currencies_does_not_alter_cache(self):
        """
            Test that the display digits do not leak into the native cache.

            Prerequisites:
                - Create a test currency with display_rounding=0.001
            Test:
                - Call get_all_currencies twice
            Expected:
                - The cached native result keeps decimal_places (2)
                - Both calls return the display digits (3)
        """
        currency = self.currency_model.create({
            'name': 'ZZT',
            'symbol': 'T€',
            'rounding': 0.01,
            'decimal_places': 2,
            'display_rounding': 0.001,
        })
        self.currency_model.get_all_currencies()
        currencies = self.currency_model.get_all_currencies()
        self.assertEqual(currencies[currency.id]['digits'][1], 3)
        native = BaseResCurrency.get_all_currencies(self.currency_model)
        self.assertEqual(native[currency.id]['digits'][1], 2)
