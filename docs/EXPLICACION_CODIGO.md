# Parte 5: explicación del código

Los números de línea corresponden a la versión entregada en el repositorio.

## 1. Conexión del backend con la base de datos

**Librería:** SQLAlchemy 2.0 (ORM), con el controlador `psycopg2` para PostgreSQL. Sin Docker usa SQLite, que viene con Python.

**Dónde se configura:**

- `app/config.py`: `DATABASE_URL` se lee de la variable de entorno del mismo nombre. En Docker la define `docker-compose.yml` (`postgresql+psycopg2://conciliador:...@db:5432/conciliador`), apuntando al servicio `db`. Si no existe, se usa `sqlite:///conciliador.db`.
- `app/database.py`, línea 11: `create_engine(config.DATABASE_URL, pool_pre_ping=True)` crea el motor con un grupo (pool) de conexiones. `pool_pre_ping` comprueba que la conexión siga viva antes de usarla, por ejemplo si PostgreSQL se reinició.
- `app/database.py`, línea 12: `Session = scoped_session(sessionmaker(...))` crea una fábrica de sesiones. Con `scoped_session` cada hilo del servidor tiene su propia sesión, así que dos peticiones simultáneas no comparten la misma.

**Tablas** (definidas en `app/models.py`, creadas por `init_db()` en `app/database.py`, línea 22, con `create_all`, que solo crea las que no existen):

| Tabla | Clase | Campos |
|---|---|---|
| `invoices` | `Invoice` (línea 16) | `number` (clave primaria), `company`, `country`, `customer`, `currency`, `amount` (Numeric 18,2), `issue_date` |
| `payments` | `Payment` (línea 42) | `id`, `transaction_id` (**único**), `date`, `reference`, `currency`, `amount`, `status`, `fee`, `source` (`csv` o `aviso`) |
| `payment_notices` | `Notice` (línea 69) | `id`, `received_at` (en UTC; la pantalla lo muestra en hora de Ecuador), `transaction_id`, `payload` (JSON tal como llegó), `signature`, `result` (aceptado/duplicado/rechazado), `detail` |
| `import_notes` | `ImportNote` (línea 86) | `id`, `message` (observaciones al cargar archivos, por ejemplo transacciones repetidas) |

Los montos usan `Numeric` y `Decimal` en Python, no `float`, para evitar errores de redondeo con dinero.

**Cuándo se abre y se cierra la conexión:**

1. Al arrancar, `create_app()` en `app/__init__.py` (líneas 16 a 20) llama a `init_db()` para crear las tablas, a `seed_if_empty()` para cargar los CSV del enunciado si la base está vacía, y luego a `close_session()` para liberar esa sesión inicial.
2. En cada petición HTTP, la primera vez que el código llama a `Session()` se toma una conexión del pool.
3. Al terminar la petición, Flask ejecuta `close_session()` (registrada en `app/__init__.py`, línea 22, con `teardown_appcontext`), que llama a `Session.remove()` (`app/database.py`, línea 30). Esto cierra la sesión y devuelve la conexión al pool, aunque la petición haya terminado con error.
4. Las conexiones físicas del pool se mantienen abiertas para reutilizarse y se cierran al detener la aplicación.

## 2. Recorrido de un aviso de pago

1. **Llega la petición.** `app/routes.py`, función `receive_notice()` (líneas 54 a 58). Toma el cuerpo **en bytes, tal como llegó**, con `request.get_data()`, y el encabezado `X-Firma`, y los pasa a `process_notice()`. Se usan los bytes crudos y no el JSON ya interpretado porque la firma se calcula sobre el texto exacto: si se volviera a convertir a JSON, cambiarían espacios u orden y la firma no coincidiría.
2. **Verificación de la firma.** `app/services/notices.py`, `process_notice()` línea 47, llama a `is_valid_signature()` (líneas 33 a 38):
   - Línea 37: `hmac.new(clave, cuerpo, hashlib.sha256).hexdigest()` calcula el HMAC-SHA256 del cuerpo con la clave `WEBHOOK_SECRET` y lo deja en hexadecimal.
   - Línea 38: `hmac.compare_digest()` compara la firma calculada con la recibida. Se usa en lugar de `==` porque tarda lo mismo sin importar dónde difieren, y así no da pistas a un atacante (ataque de tiempo).
   - Si no hay firma, no hay clave configurada o no coinciden, se llama a `_reject()` (línea 174): se guarda en `payment_notices` con resultado `rechazado` y se responde HTTP 401. **No se crea ningún pago.** Esto le pasó al Aviso 3.
3. **Lectura del JSON.** `_parse_payload()` (línea 88) valida que sea JSON, que tenga los campos `transaccion`, `referencia`, `moneda`, `monto`, `estado` y `fecha`, y que el monto sea un número. Si falla: rechazado con HTTP 400.
4. **Control de duplicados.** Línea 54: `_already_processed()` (línea 115) busca la transacción en la tabla `payments`. Como la búsqueda es en la base de datos, funciona aunque la aplicación se haya reiniciado. Si existe, `_duplicate()` (línea 181) guarda el aviso como `duplicado` y responde sin volver a aplicarlo. Esto le pasó al Aviso 2.
5. **Registro del pago.** Líneas 56 a 62: `_build_payment()` (línea 120) crea el pago normalizando referencia y moneda, y `session.flush()` lo envía a la base sin confirmar todavía. Si en ese instante otro aviso igual ya entró (dos peticiones simultáneas), la restricción `unique` de `transaction_id` lanza `IntegrityError`, se hace `rollback()` y se responde duplicado. Es una segunda barrera que no depende del paso 4.
6. **Asiento y nuevo estado.** Línea 63: `_accepted_response()` (línea 134) vuelve a conciliar con todos los pagos de la base, incluido el recién agregado, y obtiene el nuevo estado de la factura. Si el aviso está aprobado y la moneda coincide (`_generates_entry()`, línea 152), arma el asiento en `_accounting_entry()` (línea 158): débito a Bancos - Pasarela de pagos y crédito a Cuentas por cobrar clientes, por el monto del aviso.
7. **Guardado final.** Líneas 64 a 66: se agrega el registro del aviso con resultado `aceptado` y `session.commit()` confirma juntos el pago y el aviso. Si algo fallara antes del commit, no queda nada a medias.
8. **Respuesta.** `receive_notice()` devuelve el JSON con resultado, factura y asiento, con HTTP 200.

## 3. Estado de una factura

Todo está en `app/services/reconciliation.py`. La función principal es `reconcile()` (línea 29).

1. **Lectura, validación y limpieza** (`app/services/csv_reader.py`):
   - `_decode()` (línea 146) rechaza archivos que no son CSV (Excel `.xlsx`/`.xls` o PDF, reconocidos por sus primeros bytes) y lee el texto en UTF-8 o, si falla, en la codificación de Excel en Windows (cp1252).
   - `_read_rows()` (línea 127) detecta el separador (coma, punto y coma o tabulación) mirando la línea de encabezados, valida que estén todas las columnas (si se suben los archivos al revés, informa qué columnas faltan) y rechaza archivos sin datos.
   - `read_invoices()` (línea 37) y `read_payments()` (línea 64) validan cada fila con `_row_error()` (línea 23): identificador presente, monto numérico y moneda de 3 letras. Además validan la fecha y, en facturas, que el monto sea mayor a cero. Una fila inválida no detiene el proceso: se omite y se informa con su número de línea en Observaciones.
   - `normalize_code()` (línea 92) quita espacios y pasa a mayúsculas referencias, monedas y transacciones; por eso `pe-f001-0333 ` se cruza con `PE-F001-0333`.
   - `parse_amount()` (línea 97) convierte montos a `Decimal` y acepta coma decimal y separador de miles (`1,150.00`, `1.150,00`, `3,850,000`).
   - `parse_date()` (línea 113) acepta fechas `AAAA-MM-DD` o `DD/MM/AAAA` y las deja en `AAAA-MM-DD`.
2. **Duplicados:** `_deduplicate()` (línea 94) deja una sola vez cada número de transacción (TX-90005) y anota la observación.
3. **Cruce:** en `reconcile()`, cada pago busca su factura por la referencia normalizada. Si no existe, va a la lista de pagos sin factura (TX-90010).
4. **Aplicación de cada pago:** `_apply_payment()` (líneas 110 a 135), en este orden:
   - `rechazado`: no cuenta; solo se anota en el detalle (línea 113).
   - Estado desconocido: genera una observación (línea 116).
   - Moneda distinta a la de la factura: genera una observación y **no se aplica** (líneas 119 a 124). Es el caso de PE-F001-0332.
   - `reembolso`: **resta** el valor absoluto del monto de lo cobrado (líneas 125 a 129). Es el caso de TX-90012.
   - `aprobado` con monto mayor a cero: suma el monto a lo cobrado y la comisión a las comisiones (líneas 133 y 134).
5. **Decisión del estado:** `_resolve_status()` (líneas 138 a 156). Primero calcula el saldo (monto menos cobrado, nunca negativo) y después evalúa en orden:
   1. Tiene observaciones → **Observada**, con el motivo (línea 145).
   2. Lo cobrado quedó negativo (más reembolsos que cobros) → **Observada** (línea 147).
   3. Cobrado igual a 0 → **Pendiente**; si hubo reembolso, se indica «Cobro reembolsado en su totalidad» (línea 149).
   4. Cobrado menor que el monto → **Pago parcial** (línea 152).
   5. Cobrado igual al monto → **Pagada** (línea 154).
   6. Cobrado mayor que el monto → **Pago en exceso**, indicando cuánto sobra (línea 156).

   El orden importa: «Observada» va primero porque, si hay un pago en otra moneda, la factura necesita revisión aunque otros pagos la cubran.
6. **Totales:** `_currency_totals()` (línea 166) suma por moneda lo facturado, lo cobrado, las comisiones, el saldo pendiente y los pagos aprobados sin factura.

## 4. Uso de IA

**Herramienta:** Claude (Anthropic), como asistente de programación en el chat.

**Para qué se usó:**
- Generar la primera versión del código de las Partes 1 y 2, siguiendo los estándares de `docs/ESTANDARES_DE_DESARROLLO.md`, que definí antes de empezar.
- Redactar los borradores del README y de las respuestas de las Partes 3 y 4, que revisé y ajusté a mi experiencia.
- Revisar los datos del enunciado en busca de errores.

**Qué revisé, corregí o decidí yo:**
- **Aviso 3:** comprobé calculando el HMAC que la firma corresponde a un monto de 760000 y no al 76000 recibido. Por eso el rechazo es correcto y no un error del sistema.
- **Configuración en las pruebas:** las pruebas de avisos fallaban porque la clave secreta se leía al importar el módulo, antes de que la prueba la definiera. Lo corregí moviendo la configuración a `tests/conftest.py`.
- **Concurrencia en Docker:** con dos procesos de Gunicorn, los dos intentaban cargar los datos iniciales al mismo tiempo y podían chocar. Lo cambié a un proceso con 4 hilos (`--workers 1 --threads 4` en el `Dockerfile`).
- **Totales:** al principio los pagos sin factura sumaban también los rechazados; lo limité a los aprobados.
- **Extracción de la transacción en avisos rechazados:** una primera versión en una sola línea fallaba si el JSON no era un objeto; la reescribí con validaciones separadas.
- **Criterios de negocio que definí:** la comisión de un pago reembolsado se mantiene, el saldo pendiente incluye las facturas observadas, y los pagos en otra moneda no se suman al cobrado.
- **Validación de archivos:** al revisar la pantalla noté que un CSV guardado desde Excel en español (separador `;` y codificación de Windows), un `.xlsx` subido por error o montos con separador de miles no se manejaban bien, considerando que la herramienta se probará con otros archivos. Pedí agregar esas validaciones con pruebas para cada caso.
- **Formulario de avisos en la pantalla:** lo agregué para que una persona no técnica pueda ver la Parte 2 funcionando sin usar `curl`.
- Probé todo con PostgreSQL real además de SQLite, envié los tres avisos con `curl` y verifiqué el control de duplicados después de reiniciar la aplicación.
