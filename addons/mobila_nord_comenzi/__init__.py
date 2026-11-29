from . import models
from . import wizard


def uninstall_hook(env):
    """La dezinstalare, eticheta câmpului vat pentru Moldova revine la cea standard (goală în `base`)."""
    env.ref("base.md").vat_label = False
