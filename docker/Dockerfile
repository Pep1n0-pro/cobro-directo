# Odoo 19 Community oficial + arranque que arma la configuración con los secretos del .env
FROM odoo:19

USER root
COPY docker/odoo.conf /etc/odoo/odoo.base.conf
COPY docker/arranque.sh /usr/local/bin/arranque-cobro.sh
RUN chmod 755 /usr/local/bin/arranque-cobro.sh

# La configuración final (con contraseñas) se escribe al arrancar, solo dentro del contenedor
ENV ODOO_RC=/tmp/odoo.conf

USER odoo
ENTRYPOINT ["/usr/local/bin/arranque-cobro.sh"]
CMD ["odoo"]
