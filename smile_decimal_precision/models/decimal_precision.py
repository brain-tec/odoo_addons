# (C) 2025 Smile (<http://www.smile.fr>)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import math

from odoo import api, fields, models, tools
from odoo.tools import float_utils


class DecimalPrecision(models.Model):
    _inherit = 'decimal.precision'

    display_digits = fields.Integer(
        'Display Digits', required=True,
        compute='_compute_display_digits', store=True, readonly=False,
        precompute=True,
        help="Number of decimals displayed. Set to Digits when Digits "
             "changes: set it after Digits to display fewer or more "
             "decimals than computed.")

    _display_digits_positive = models.Constraint(
        'CHECK (display_digits >= 0)',
        "The display digits cannot be negative.",
    )

    @api.depends('digits')
    def _compute_display_digits(self):
        # Display as computed until display_digits is deliberately set (on
        # install, existing precisions keep their current display).
        for record in self:
            record.display_digits = record.digits

    def _reset_web_client_caches(self):
        # The web client keeps the field descriptions (with their digits) in
        # the browser, under a key that follows the registry sequence only.
        # Signal a registry change so that one page reload is enough.
        self.env.registry.registry_invalidated = True

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        self._reset_web_client_caches()
        return records

    def _get_client_values(self):
        return [(r.name, r.digits, r.display_digits) for r in self]

    def write(self, vals):
        before = self._get_client_values()
        # Writing digits recomputes display_digits, even with the same value
        # (data update, import...): keep the custom ones in that case.
        kept = []
        if 'digits' in vals and 'display_digits' not in vals:
            digits = int(vals['digits'] or 0)
            kept = [(r, r.display_digits) for r in self if r.digits == digits]
        res = super().write(vals)
        for record, display_digits in kept:
            if record.display_digits != display_digits:
                super(DecimalPrecision, record).write(
                    {'display_digits': display_digits})
        # A registry change reloads it in every worker: only when needed.
        if self._get_client_values() != before:
            self._reset_web_client_caches()
        return res

    def unlink(self):
        res = super().unlink()
        self._reset_web_client_caches()
        return res

    @api.model
    @tools.ormcache('application', cache='stable')
    def display_precision_get(self, application):
        # Same cache as the native precision_get: it is cleared by
        # decimal.precision create/write/unlink, and not by the frequent
        # clears of the 'default' cache.
        self.flush_model(['name', 'display_digits'])
        self.env.cr.execute(
            'select display_digits from decimal_precision where name=%s',
            (application,))
        res = self.env.cr.fetchone()
        return res[0] if res else 2

    @api.model
    def _get_price_decimals(self, value, currency, maximum=6):
        """ Decimals of a 'Product Price' printed in a report or on the portal.

        Single rule of every printed price:
        - never fewer decimals than the currency displays;
        - display digits lower than digits cap the decimals;
        - else they are the minimum, if higher than usual (2, the default
          precision, adds no decimals to a currency without any), and the
          decimals of the value are not hidden.

        :param maximum: significant decimals of the value shown beyond the
            minimum (6 at most, like res.currency.rounding)
        """
        digits = self.precision_get('Product Price')
        display = self.display_precision_get('Product Price')
        currency_decimals = currency.display_decimal_places
        if display < digits:
            decimals = max(display, currency_decimals)
        else:
            minimum = display if display > max(currency_decimals, 2) \
                else currency_decimals
            # As the native widgets: beyond 15 digits, only float noise
            int_digits = int(math.log10(abs(value))) + 1 if value else 1
            maximum = min(maximum, max(14 - int_digits, 0))
            decimal_part = float_utils.float_split_str(
                value, max(minimum, maximum))[1]
            decimals = max(minimum, len(decimal_part.rstrip('0')))
        return min(decimals, 6)

    @staticmethod
    def get_display_precision(env, application):
        res = 2
        dp = env['decimal.precision']
        if hasattr(dp, 'display_precision_get'):
            res = dp.display_precision_get(application)
        return 16, res
