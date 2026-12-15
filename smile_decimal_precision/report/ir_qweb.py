# (C) 2025 Smile (<http://www.smile.fr>)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models
from odoo.tools import float_compare
from odoo.addons.smile_decimal_precision.models.fields import is_price


# Float prices not expressed in the currency_id of their record
_PRICE_CURRENCIES = {
    ('hr.expense', 'price_unit'): 'company_currency_id',
    ('purchase.requisition.line', 'price_unit'): 'requisition_id.currency_id',
    ('stock.lot', 'standard_price'): 'company_currency_id',
}


class IrQwebFieldFloat(models.AbstractModel):
    _inherit = 'ir.qweb.field.float'

    @api.model
    def _get_price_currency(self, record, field_name):
        """ Currency of a float price: it has no currency_field. """
        path = _PRICE_CURRENCIES.get((record._name, field_name))
        if not path:
            path = 'currency_id'
            if field_name == 'standard_price' \
                    and 'cost_currency_id' in record._fields:
                path = 'cost_currency_id'
        return (
            path.split('.')[0] in record._fields and record.mapped(path)
        ) or self.env.company.currency_id

    @api.model
    def value_to_html(self, value, options):
        # t-options {'decimal_precision': 'Product Price'}: the native method
        # uses the computation digits.
        if 'decimal_precision' in options:
            options = dict(options)
            application = options.pop('decimal_precision')
            precision = self.env['decimal.precision']
            if application == 'Product Price':
                currency = options.get('display_currency') \
                    or self.env.company.currency_id
                # price_reference: the price this value is computed from, to
                # print both with the same decimals. Without it, a computed
                # value is not shown beyond the computation digits.
                reference = options.get('price_reference')
                if reference is None:
                    decimals = precision._get_price_decimals(
                        value, currency, precision.precision_get(application))
                else:
                    decimals = precision._get_price_decimals(
                        reference, currency)
                # A template may ask for more decimals. Also else the native
                # method may trim down to the field minimum
                decimals = max(decimals, options.get('min_precision') or 0)
                options['min_precision'] = decimals
            else:
                decimals = precision.display_precision_get(application)
            options['precision'] = decimals
        return super().value_to_html(value, options)

    @api.model
    def record_to_html(self, record, field_name, options):
        # Since Odoo 19, the native method reads field.get_digits() and
        # field.get_min_display_digits() (computation digits): use the display
        # digits instead.
        field = record._fields[field_name]
        explicit = 'precision' in options or 'decimal_precision' in options
        if options.get('decimal_precision') == 'Product Price':
            # Same currency and decimals as without the option
            options = dict(options)
            options.setdefault(
                'display_currency',
                self._get_price_currency(record, field_name))
            options.setdefault('price_reference', record[field_name])
            # Not the field minimum: only one asked by the template
            options.setdefault('min_precision', 0)
            return super().record_to_html(record, field_name, options)
        if is_price(field) and not explicit:
            currency = options.get('display_currency') \
                or self._get_price_currency(record, field_name)
            decimals = self.env['decimal.precision']._get_price_decimals(
                record[field_name], currency)
            # A template may ask for more decimals
            decimals = max(decimals, options.get('min_precision') or 0)
            options = dict(
                options, precision=decimals, min_precision=decimals)
        desc = field.get_description(
            record.env, ['digits', 'min_display_digits'])
        if not explicit and 'precision' not in options and desc.get('digits'):
            options = dict(options, precision=desc['digits'][1])
        if 'min_precision' not in options and desc.get('min_display_digits'):
            options = dict(options, min_precision=desc['min_display_digits'])
        return super().record_to_html(record, field_name, options)


class IrQwebFieldMonetary(models.AbstractModel):
    _inherit = 'ir.qweb.field.monetary'

    @api.model
    def record_to_html(self, record, field_name, options):
        # A price printed as monetary, like the unit price on the portal: the
        # native widget only uses the currency decimals.
        if is_price(record._fields[field_name]):
            options = dict(options, is_price=True)
        return super().record_to_html(record, field_name, options)

    @api.model
    def _get_display_decimals(self, value, currency, options):
        """ Decimals to display instead of the currency ones, else None. """
        if options.get('is_price'):
            # A converted amount is not shown beyond the minimum
            from_currency = options.get('from_currency')
            converted = from_currency and from_currency != currency
            # Also when equal to the currency ones: a unit price is not
            # rounded to the currency rounding (e.g. 0.05), as elsewhere
            return self.env['decimal.precision']._get_price_decimals(
                value, currency, 0 if converted else 6)
        if currency.display_rounding:
            return currency.display_decimal_places
        return None

    @api.model
    def value_to_html(self, value, options):
        currency = options.get('display_currency')
        decimals = (
            self._get_display_decimals(value, currency, options)
            if currency and isinstance(value, (int, float)) else None)
        if decimals is not None and 'decimal_places' not in options:
            options = dict(options)
            # Convert first: the virtual currency below has no rates
            from_currency = options.pop('from_currency', None)
            if from_currency:
                company_id = options.get('company_id')
                value = from_currency._convert(
                    value, currency,
                    self.env['res.company'].browse(company_id)
                    if company_id else self.env.company,
                    options.get('date') or fields.Date.today(),
                    round=False)
            # An amount first follows a cash rounding (e.g. 0.05), unless
            # more decimals are displayed. Not a unit price, and no other
            # rounding: the value would be rounded twice. With a cash
            # rounding this is wanted: as a stored amount prints.
            cash_rounding = float_compare(
                currency.rounding, 10 ** -currency.decimal_places,
                precision_digits=6)
            if cash_rounding and not options.get('is_price') \
                    and currency.display_decimal_places \
                    <= currency.decimal_places:
                value = currency.round(value)
            # A virtual currency rounding at the display decimals: the native
            # method then rounds, detects zero and formats consistently.
            options['display_currency'] = currency.new({
                'name': currency.name,
                'symbol': currency.symbol,
                'position': currency.position,
                # rounding has 6 decimals at most: beyond, it would be 0
                'rounding': 10 ** -min(decimals, 6),
            })
        return super().value_to_html(value, options)
