from . import controllers
from . import models
from . import wizard

import odoo.addons.payment as payment  # evita importaciones circulares con payment

from .const import CODIGO


def post_init_hook(env):
    payment.setup_provider(env, CODIGO)


def uninstall_hook(env):
    payment.reset_payment_provider(env, CODIGO)
