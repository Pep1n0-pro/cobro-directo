# Odoo 19 Community oficial + arranque que arma la configuración con los secretos del .env
FROM odoo:19

USER root
COPY docker/odoo.conf /etc/odoo/odoo.base.conf
COPY docker/arranque.sh /usr/local/bin/arranque-cobro.sh
RUN chmod 755 /usr/local/bin/arranque-cobro.sh

# Los módulos y los scripts van dentro de la imagen. Para programar, docker-compose.yml los monta
# encima desde la carpeta; la demo pública (docker-compose.jurado.yml) usa los de la imagen, así no
# depende de que Docker Desktop tenga bien compartida la carpeta de Windows.
COPY addons /mnt/extra-addons
COPY docker/scripts /opt/cobro

# La configuración final (con contraseñas) se escribe al arrancar, solo dentro del contenedor
ENV ODOO_RC=/tmp/odoo.conf

USER odoo
ENTRYPOINT ["/usr/local/bin/arranque-cobro.sh"]
CMD ["odoo"]
