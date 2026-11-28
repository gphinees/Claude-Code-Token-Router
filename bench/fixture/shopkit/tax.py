VAT_RATES = {"FR": 0.20, "DE": 0.19, "ES": 0.21}


def vat_amount(net, country):
    rate = VAT_RATES.get(country, 0.0)
    return round(net * rate, 2)


def gross_price(net, country):
    return round(net + vat_amount(net, country), 2)


def rate_for(country):
    return VAT_RATES.get(country, 0.0)
