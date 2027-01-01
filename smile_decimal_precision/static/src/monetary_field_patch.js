import { patch } from "@web/core/utils/patch";
import { formatMonetary } from "@web/views/fields/formatters";
import { MonetaryField } from "@web/views/fields/monetary/monetary_field";

// Decimals of the value (6 at most, and without float noise: 15 digits).
function significantDecimals(value) {
    const intDigits = value ? Math.floor(Math.log10(Math.abs(value))) + 1 : 1;
    const maximum = Math.min(6, Math.max(14 - intDigits, 0));
    const [, decimals = ""] = Math.abs(value || 0).toFixed(maximum).split(".");
    return decimals.replace(/0+$/, "").length;
}

// Monetary widgets with the option field_digits (product sales price...) follow
// the rule of the printed prices, see decimal.precision._get_price_decimals.
patch(MonetaryField.prototype, {
    get isPriceWithPrecision() {
        const field = this.props.record.fields[this.props.name];
        return Boolean(
            this.props.useFieldDigits &&
                this.currency?.digits &&
                typeof field.price_display_digits === "number"
        );
    },
    get currencyDigits() {
        if (!this.isPriceWithPrecision) {
            return super.currencyDigits;
        }
        const field = this.props.record.fields[this.props.name];
        const [total, currencyDecimals] = this.currency.digits;
        // Capped (display digits lower than digits), never below the currency
        const display = field.price_display_digits;
        if (field.price_digits_capped) {
            return [total, Math.min(Math.max(display, currencyDecimals), 6)];
        }
        // A default precision (2) adds no decimals to a currency without any
        const minimum = display > Math.max(currencyDecimals, 2) ? display : currencyDecimals;
        // Not this.value: the getter of some widgets reads currencyDigits
        const value = this.props.record.data[this.props.name];
        // 6 decimals at most, as in reports
        return [total, Math.min(Math.max(minimum, significantDecimals(value)), 6)];
    },
    get formattedValue() {
        if (
            !this.isPriceWithPrecision ||
            (this.props.inputType === "number" && !this.props.readonly && this.value)
        ) {
            return super.formattedValue;
        }
        // No minDigits: the native getter would trim the zeros down to the
        // field minimum, even below the decimals computed above
        return formatMonetary(this.value, {
            digits: this.currencyDigits,
            currencyId: this.currencyId,
            noSymbol: !this.props.readonly || this.props.hideSymbol,
            trailingZeros: this.props.trailingZeros,
        });
    },
});
