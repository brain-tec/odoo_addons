# (C) 2025 Smile (<http://www.smile.fr>)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from psycopg2 import IntegrityError

from odoo.tests import TransactionCase
from odoo.tools import mute_logger


class TestDecimalPrecision(TransactionCase):

    def setUp(self):
        super().setUp()
        self.dp_model = self.env['decimal.precision']

    def test_01_create_decimal_precision(self):
        """
            Test creation of decimal precision with display_digits.
            Prerequisites:
                - Access to decimal.precision model
            Test:
                - Create decimal precision with display_digits=3
            Expected:
                - The created record should have display_digits=3
        """
        dp = self.dp_model.create({
            'name': 'Test Precision',
            'digits': 4,
            'display_digits': 3
        })
        self.assertEqual(dp.display_digits, 3)

    def test_02_display_precision_get(self):
        """
            Test display_precision_get method with existing precision.
            Prerequisites:
                - Create decimal precision with display_digits=3
            Test:
                - Call display_precision_get with the created precision name
            Expected:
                - Method should return 3 (the display_digits value)
        """
        self.dp_model.create({
            'name': 'Test Precision',
            'digits': 4,
            'display_digits': 3
        })
        result = self.dp_model.display_precision_get('Test Precision')
        self.assertEqual(result, 3)

    def test_03_display_precision_get_default(self):
        """
            Test display_precision_get method with non-existent precision.
            Prerequisites:
                - No precision with the name 'Non Existent'
            Test:
                - Call display_precision_get with a non-existent precision name
            Expected:
                - Method should return default value 2
        """
        result = self.dp_model.display_precision_get('Non Existent')
        self.assertEqual(result, 2)

    def test_04_get_display_precision(self):
        """
            Test get_display_precision method with existing precision.
            Prerequisites:
                - Create decimal precision with display_digits=3
            Test:
                - Call get_display_precision with the created precision name
            Expected:
                - Method should return tuple (16, 3)
        """
        self.dp_model.create({
            'name': 'Test Precision',
            'digits': 4,
            'display_digits': 3
        })
        result = self.dp_model.get_display_precision(self.env,
                                                     'Test Precision')
        self.assertEqual(result, (16, 3))

    def test_05_get_display_precision_default(self):
        """
            Test get_display_precision method with non-existent precision.
            Prerequisites:
                - No precision with the name 'Non Existent'
            Test:
                - Call get_display_precision with a non-existent precision name
            Expected:
                - Method should return default tuple (16, 2)
        """
        result = self.dp_model.get_display_precision(self.env, 'Non Existent')
        self.assertEqual(result, (16, 2))

    def test_05b_display_digits_default_to_digits(self):
        """
            Test that display_digits follows digits unless set.
            Test:
                - Create a precision with digits only
                - Change digits only
                - Change digits and display_digits together
            Expected:
                - display_digits equals digits (4, then 6)
                - An explicit display_digits is kept (3)
        """
        dp = self.dp_model.create({'name': 'Test Precision', 'digits': 4})
        self.assertEqual(dp.display_digits, 4)
        dp.digits = 6
        self.assertEqual(dp.display_digits, 6)
        dp.write({'digits': 5, 'display_digits': 3})
        self.assertEqual((dp.digits, dp.display_digits), (5, 3))

    def test_05c_same_digits_keep_display_digits(self):
        """
            Expected:
                - Writing the same digits keeps a custom display_digits
                - Changing digits resets it
        """
        dp = self.dp_model.create(
            {'name': 'Test Precision', 'digits': 5, 'display_digits': 2})
        dp.write({'digits': 5})
        self.assertEqual(dp.display_digits, 2)
        dp.write({'digits': 4})
        self.assertEqual(dp.display_digits, 4)

    def test_05d_negative_display_digits(self):
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'):
            self.dp_model.create(
                {'name': 'Test Precision', 'digits': 2, 'display_digits': -1})

    def test_05e_registry_signaled_only_on_change(self):
        """
            Expected:
                - The registry is signaled only when the name, the digits or
                  the display digits really change
        """
        dp = self.dp_model.create({'name': 'Test Precision', 'digits': 4})
        registry = self.env.registry
        for vals, expected in [
            ({'digits': 4}, False),
            ({'name': 'Test Precision'}, False),
            ({'display_digits': 3}, True),
            ({'digits': 5}, True),
            ({'name': 'Other Precision'}, True),
        ]:
            registry.registry_invalidated = False
            dp.write(vals)
            self.assertEqual(registry.registry_invalidated, expected, vals)
