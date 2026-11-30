"""Utilitare comune pentru mesajele în română."""

GROUP_MANAGER = "mobila_nord_comenzi.group_manager"
GROUP_VANZARI = "sales_team.group_sale_salesman"
GROUP_CONTABIL = "account.group_account_invoice"
GROUP_ADMIN = "base.group_system"
GROUP_PRODUCTIE = "mobila_nord_comenzi.group_productie"
GROUP_MONTATOR = "mobila_nord_comenzi.group_montator"

# Indicator de context folosit DOAR la importul inițial, de Administrator (vezi spec. 7.4)
CTX_IMPORT_INITIAL = "mobila_nord_import_initial"


def fmt_ro(value):
    """Formatează un număr în stil românesc: 10 000,5 / 49,99 / 1 (fără ,00)."""
    text = f"{value:,.2f}".replace(",", " ").replace(".", ",")
    if text.endswith(",00"):
        text = text[:-3]
    return text


def is_import_initial(env):
    """Importul inițial e permis doar Administratorului, cu indicatorul de context."""
    return bool(env.context.get(CTX_IMPORT_INITIAL)) and env.user.has_group(GROUP_ADMIN)


def is_teren(user):
    """Producția și Montatorul (utilizatori din teren)."""
    return user.has_group(GROUP_PRODUCTIE) or user.has_group(GROUP_MONTATOR)
