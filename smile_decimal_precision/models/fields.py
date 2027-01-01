# (C) 2025 Smile (<http://www.smile.fr>)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.fields import Field
from odoo.addons.smile_decimal_precision.models import DecimalPrecision as dp


native_get_description = Field.get_description


def is_price(field):
    return 'Product Price' in (
        getattr(field, '_min_display_digits', None),
        getattr(field, '_digits', None))


def _set_price_attributes(field, env, attributes, desc):
    """ Tell the monetary widget which fields are prices, to apply the rule
    of decimal.precision._get_price_decimals. """
    if not is_price(field) or not _wanted(attributes, 'digits'):
        return
    precision = env['decimal.precision']
    display = precision.display_precision_get('Product Price')
    desc['price_display_digits'] = display
    desc['price_digits_capped'] = \
        display < precision.precision_get('Product Price')


def _wanted(attributes, attr):
    return attributes is None or attr in attributes


def _set_named_digits(field, env, attributes, desc):
    """ digits='Product Unit', 'Stock Weight'...: computed with digits,
    displayed with display_digits. Return True if the field uses one. """
    application = getattr(field, '_related__digits', None)
    if not isinstance(application, str):
        return False
    if _wanted(attributes, 'digits'):
        desc['digits'] = dp.get_display_precision(env, application)
    return True


def _set_min_display_digits(field, env, attributes, desc):
    """ min_display_digits='Product Price' (digits=False): stored unrounded,
    displayed with at least N decimals. display_digits replaces that minimum,
    and also becomes the maximum when lower than digits. """
    application = getattr(field, '_min_display_digits', None)
    if not isinstance(application, str):
        return
    # 6 decimals at most, as in reports: beyond, the web client would round
    # at 6 and then pad with zeros
    display = min(dp.get_display_precision(env, application)[1], 6)
    if _wanted(attributes, 'min_display_digits'):
        desc['min_display_digits'] = display
    digits = env['decimal.precision'].precision_get(application)
    if _wanted(attributes, 'digits') and display < digits:
        desc['digits'] = (16, display)


def new_get_description(self, env, attributes=None):
    desc = native_get_description(self, env, attributes)
    # The patch is global to the server: do nothing in a database where the
    # module is not installed.
    if hasattr(env['decimal.precision'], 'display_precision_get'):
        if not _set_named_digits(self, env, attributes, desc):
            _set_min_display_digits(self, env, attributes, desc)
        _set_price_attributes(self, env, attributes, desc)
    return desc


Field.get_description = new_get_description
