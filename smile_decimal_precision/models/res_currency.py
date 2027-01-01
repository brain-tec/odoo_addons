# (C) 2025 Smile (<http://www.smile.fr>)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

import logging
import math

from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class ResCurrency(models.Model):
    _inherit = 'res.currency'

    display_rounding = fields.Float(
        'Display Rounding Factor', digits=(12, 6),
        help="Only sets the number of decimals displayed: 0.001 displays 3 "
             "decimals, 0.05 displays 2 (amounts are not rounded to a multiple "
             "of it), 1 or more displays none. Leave 0 to use the currency "
             "decimal places.")
    display_decimal_places = fields.Integer(
        compute='_get_display_decimal_places')

    _display_rounding_positive = models.Constraint(
        'CHECK (display_rounding >= 0)',
        "The display rounding factor cannot be negative.",
    )

    @api.depends('rounding', 'display_rounding')
    def _get_display_decimal_places(self):
        for record in self:
            _logger.debug(
                "Currency [%s] %s: rounding = %s, display_rounding = %s",
                record.id, record.name, record.rounding,
                record.display_rounding)
            if not record.display_rounding:
                record.display_decimal_places = record.decimal_places
            elif 0 < record.display_rounding < 1:
                record.display_decimal_places = \
                    int(math.ceil(math.log10(1 / record.display_rounding)))
            else:
                record.display_decimal_places = 0

    @api.model
    def get_all_currencies(self):
        # Since Odoo 19, the web client gets the currencies from
        # res.currency.get_all_currencies (ir.http.get_currencies is
        # deprecated): send the display decimal places instead.
        res = super().get_all_currencies()
        display = {
            currency.id: currency.display_decimal_places
            for currency in self.sudo().browse(list(res))
        }
        return {
            currency_id: dict(
                vals, digits=[vals['digits'][0], display[currency_id]])
            for currency_id, vals in res.items()
        }
