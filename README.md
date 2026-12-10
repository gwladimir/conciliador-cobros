# Conciliador de cobros – Sudcorp

Aplicación web que concilia los cobros de la pasarela de pagos con las facturas de Sudcorp Ecuador, Colombia y Perú, recibe avisos de pago firmados y guarda toda la información en una base de datos PostgreSQL.

Postulante: Wladimir Gualoto – Prueba técnica para Analista Senior de Desarrollo y Mantenimiento de Sistemas.

---

## Cómo probarlo (menos de 10 minutos)

**Requisito único:** tener instalado [Docker Desktop](https://www.docker.com/products/docker-desktop/) (gratuito) y abierto.

1. Descargar el proyecto (botón **Code → Download ZIP** en GitHub) y descomprimirlo.
2. Abrir una terminal dentro de la carpeta del proyecto y ejecutar:

   ```bash
   docker compose up --build
   ```

   En Windows también se puede hacer doble clic en `iniciar.bat`; en Linux o Mac, ejecutar `./iniciar.sh`. En Windows, Docker Desktop debe estar abierto (ícono de la ballena en la barra de tareas) antes de ejecutar el comando.
3. Abrir en el navegador: **http://localhost:8000**

La primera vez la aplicación carga automáticamente los archivos `facturas.csv` y `pagos.csv` del enunciado, así que la pantalla ya muestra la conciliación.

Para detenerla: `Ctrl + C` en la terminal. Para borrar también la base de datos: `docker compose down -v`.

### Si Docker no arranca en Windows

En una computadora donde Docker Desktop se instala por primera vez, puede aparecer el mensaje **"Virtual Machine Platform is not enabled"** y el estado **Engine stopped**. Windows trae apagada una función que Docker necesita. Para activarla:

1. Abrir **PowerShell como administrador** (Inicio → escribir PowerShell → clic derecho → Ejecutar como administrador).
2. Ejecutar:

   ```powershell
   Enable-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform -NoRestart; wsl --install --no-distribution
   ```

3. **Reiniciar Windows** (obligatorio) y volver a abrir Docker Desktop hasta que diga **Engine running**.

Si después aparece un mensaje sobre *virtualization* o *BIOS*, hay que activar la virtualización en la configuración del equipo (BIOS/UEFI), según el fabricante.

Otros casos:

| Mensaje | Solución |
|---|---|
| `port is already allocated` (puerto 8000 ocupado) | Cerrar el programa que usa el puerto 8000, o cambiar en `docker-compose.yml` la línea `"8000:8000"` por `"8080:8000"` y abrir http://localhost:8080 |
| `docker: command not found` o `no se reconoce` | Docker Desktop no está instalado o no está abierto |
| En Mac, `./iniciar.sh: Permission denied` | Ejecutar `docker compose up --build` directamente |

### Qué se ve en la pantalla

| Sección | Contenido |
|---|---|
| 1. Cargar archivos | Subir otros `facturas.csv` y `pagos.csv` y conciliar; botón para descargar `resultado.csv` |
| 2. Totales por moneda | Total facturado, cobrado, comisiones, saldo pendiente y pagos sin factura |
| 3. Estado de las facturas | Estado de cada factura con el motivo |
| 4. Pagos sin factura | Cobros cuya referencia no existe |
| 5. Observaciones | Problemas encontrados en los archivos (por ejemplo, transacciones repetidas) |
| 6. Avisos recibidos | Historial de avisos con su resultado: aceptado, duplicado o rechazado |
| 7. Enviar un aviso de prueba | Formulario para enviar los avisos del enunciado (u otros) sin usar la consola |

### Probar con otros archivos

- **Desde la pantalla:** sección 1, elegir los dos archivos y pulsar **Conciliar**.
- **Por consola, sin base de datos:**

  ```bash
  docker compose run --rm app python -m app.cli data/facturas.csv data/pagos.csv -o resultado.csv
  ```

  Sin Docker: `python -m app.cli ruta/facturas.csv ruta/pagos.csv -o resultado.csv`

Los archivos deben tener los mismos encabezados que los del enunciado (en cualquier orden).

**Validaciones de los archivos:**

| Situación | Qué hace la aplicación |
|---|---|
| CSV guardado desde Excel en español (separador `;`, codificación de Windows, BOM) | Lo lee normalmente |
| Montos `1150.00`, `1,150.00`, `1.150,00`, `40,50`, `3,850,000` | Los interpreta correctamente |
| Fechas `2026-11-04` o `04/11/2026` | Las acepta |
| Espacios, minúsculas o líneas vacías | Se limpian (`pe-f001-0333 ` → `PE-F001-0333`) |
| Archivos subidos al revés o con columnas faltantes | No carga nada y dice qué columnas faltan |
| Archivo Excel (`.xlsx`, `.xls`) o PDF | No carga nada y pide guardarlo como CSV |
| Archivo sin datos | No carga nada y lo informa |
| Fila con monto, moneda o fecha inválidos | Omite esa fila e informa su número de línea en Observaciones |
| Transacción repetida | La cuenta una sola vez e informa la observación |

### Ejecutar sin Docker (opcional)

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export WEBHOOK_SECRET=sudcorp-prueba-2026   # Windows: set WEBHOOK_SECRET=sudcorp-prueba-2026
python -m flask --app wsgi run --port 8000
```

Sin la variable `DATABASE_URL` se usa una base SQLite local (`conciliador.db`).

### Configuración

Nada sensible está escrito en el código: todo se configura con variables de entorno. Para cambiarlas, copiar `.env.example` como `.env`, editar los valores y volver a ejecutar `docker compose up --build`. Sin `.env`, se usan los valores de la prueba.

| Variable | Para qué sirve | Valor por defecto |
|---|---|---|
| `WEBHOOK_SECRET` | Clave secreta para verificar la firma de los avisos | `sudcorp-prueba-2026` (la del enunciado) |
| `DB_PASSWORD` | Contraseña de PostgreSQL | `conciliador` |
| `DATABASE_URL` | Conexión a la base de datos (Docker la arma sola) | PostgreSQL en Docker; SQLite sin Docker |
| `ACCOUNT_DEBIT` | Cuenta al debe del asiento de cobro | `1.1.02 Bancos - Pasarela de pagos` |
| `ACCOUNT_CREDIT` | Cuenta al haber del asiento de cobro | `1.1.03 Cuentas por cobrar clientes` |
| `DISPLAY_TIMEZONE` | Zona horaria para mostrar la hora de los avisos | `America/Guayaquil` |

La clave de la prueba va como valor por defecto solo para que el proyecto funcione sin configuración. En producción se guardaría en un gestor de secretos (ver Parte 3) y `.env` está excluido del repositorio.

### Pruebas automáticas

```bash
docker compose run --rm app python -m pytest -q
```

Resultado: 34 pruebas correctas (estados de las 10 facturas, pagos sin factura, duplicados, totales, validación de archivos y formatos, y los tres avisos).

---

## Parte 1: conciliador de cobros

Resultado con los archivos del enunciado (archivo [`resultado.csv`](resultado.csv)):

| Factura | Moneda | Monto | Cobrado | Estado | Motivo |
|---|---|---:|---:|---|---|
| EC-001-001-000101 | USD | 1,150.00 | 0.00 | Pendiente | TX-90001 cobró la factura y TX-90012 la reembolsó completa |
| EC-001-001-000102 | USD | 480.50 | 480.50 | Pagada | Dos pagos: TX-90002 + TX-90003 |
| EC-001-001-000103 | USD | 2,300.00 | 0.00 | Pendiente | TX-90004 fue rechazado |
| EC-001-001-000104 | USD | 95.20 | 0.00 | Pendiente | Sin pagos en el archivo (se paga con el Aviso 1 de la Parte 2) |
| CO-FE-2045 | COP | 3,850,000 | 3,850,000 | Pagada | TX-90005 venía repetida; se contó una sola vez |
| CO-FE-2046 | COP | 12,400,000 | 24,800,000 | Pago en exceso | Dos transacciones distintas (TX-90006 y TX-90007) por el total |
| CO-FE-2047 | COP | 760,000 | 0 | Pendiente | Sin pagos |
| PE-F001-0331 | PEN | 5,200.00 | 5,200.00 | Pagada | |
| PE-F001-0332 | PEN | 1,890.40 | 0.00 | Observada | TX-90009 llegó en USD y la factura es en PEN; no se aplicó |
| PE-F001-0333 | PEN | 9,700.00 | 9,700.00 | Pagada | La referencia venía como `pe-f001-0333 ` (minúsculas y espacio); se normalizó |

**Pagos sin factura:** TX-90010 (PEN 640.00), referencia PE-F001-0399, que no existe.

**Totales por moneda:**

| Moneda | Total cobrado | Total comisiones | Saldo pendiente |
|---|---:|---:|---:|
| COP | 28,650,000.00 | 859,500.00 | 760,000.00 |
| PEN | 14,900.00 | 447.00 | 1,890.40 |
| USD | 480.50 | 48.92 | 3,545.20 |

**Criterios aplicados:**

- **Total cobrado:** suma de los pagos aprobados aplicados a facturas, menos los reembolsos.
- **Comisiones:** se suman las de los pagos aprobados aplicados. La comisión de un pago que luego se reembolsa se mantiene, porque la pasarela ya la cobró.
- **Saldo pendiente:** lo que falta cobrar de cada factura, incluidas las observadas. Una factura con pago en exceso no suma saldo negativo; el exceso se informa en el detalle.
- Los pagos sin factura y los de moneda distinta no se suman al cobrado. Se muestran aparte para que alguien los revise.
- **Formato de `resultado.csv`:** una fila por factura (`tipo=FACTURA`), por pago sin factura (`PAGO_SIN_FACTURA`), por moneda (`TOTAL`) y por observación (`OBSERVACION`), para poder filtrarlo en Excel.

---

## Parte 2: avisos de pago

**Endpoint:** `POST http://localhost:8000/api/avisos`, con el JSON en el cuerpo y la firma en el encabezado `X-Firma`.
El historial de avisos se consulta en `GET /api/avisos` o en la sección 6 de la pantalla.

Los avisos del enunciado están en `data/aviso1.json` y `data/aviso3.json`, exactamente como llegan (sin cambiar espacios ni orden). Se enviaron con `curl` y `--data-binary`, que envía el archivo sin modificarlo:

```bash
# Aviso 1
curl -X POST http://localhost:8000/api/avisos \
  -H "Content-Type: application/json" \
  -H "X-Firma: a8e551e20f83ae7355dda46020063f2bd25b8f89227ff51ca001c8a7f6d89c30" \
  --data-binary @data/aviso1.json

# Aviso 2 (mismo contenido y firma)
curl -X POST http://localhost:8000/api/avisos \
  -H "Content-Type: application/json" \
  -H "X-Firma: a8e551e20f83ae7355dda46020063f2bd25b8f89227ff51ca001c8a7f6d89c30" \
  --data-binary @data/aviso1.json

# Aviso 3
curl -X POST http://localhost:8000/api/avisos \
  -H "Content-Type: application/json" \
  -H "X-Firma: f8013a32cf5950d670224038755a7aa776ab9dfb526c30b54e828ec0467caaf5" \
  --data-binary @data/aviso3.json
```

**En Windows** (PowerShell o CMD), los mismos comandos en una sola línea, con `curl.exe`, que viene incluido en Windows 10 y 11:

```powershell
curl.exe -X POST http://localhost:8000/api/avisos -H "Content-Type: application/json" -H "X-Firma: a8e551e20f83ae7355dda46020063f2bd25b8f89227ff51ca001c8a7f6d89c30" --data-binary "@data/aviso1.json"
curl.exe -X POST http://localhost:8000/api/avisos -H "Content-Type: application/json" -H "X-Firma: a8e551e20f83ae7355dda46020063f2bd25b8f89227ff51ca001c8a7f6d89c30" --data-binary "@data/aviso1.json"
curl.exe -X POST http://localhost:8000/api/avisos -H "Content-Type: application/json" -H "X-Firma: f8013a32cf5950d670224038755a7aa776ab9dfb526c30b54e828ec0467caaf5" --data-binary "@data/aviso3.json"
```

Se usa `curl.exe` y no `curl` porque en PowerShell `curl` es un alias de otro comando.

**Sin consola:** en la pantalla, sección 7, los botones **Cargar Aviso 1 (y 2)** y **Cargar Aviso 3** llenan el contenido y la firma; luego **Enviar aviso** muestra la respuesta. Enviar el Aviso 1 dos veces reproduce el Aviso 2.

### Respuestas obtenidas

**Aviso 1 – HTTP 200, aceptado.** La firma es válida, la transacción es nueva y está aprobada. Se genera el asiento y la factura pasa de Pendiente a Pagada:

```json
{
  "resultado": "aceptado",
  "transaccion": "TX-90013",
  "mensaje": "Aviso TX-90013 registrado; factura EC-001-001-000104 queda en estado Pagada",
  "factura": {"numero": "EC-001-001-000104", "estado": "Pagada", "cobrado": "95.20", "saldo": "0.00"},
  "asiento": {
    "fecha": "2026-11-25",
    "moneda": "USD",
    "concepto": "Cobro TX-90013 factura EC-001-001-000104 - Distribuidora Sierra",
    "lineas": [
      {"cuenta": "1.1.02 Bancos - Pasarela de pagos", "debe": "95.20", "haber": "0.00"},
      {"cuenta": "1.1.03 Cuentas por cobrar clientes", "debe": "0.00", "haber": "95.20"}
    ]
  }
}
```

En palabras simples: entra dinero a la cuenta de la pasarela (debe) y se cancela la deuda del cliente (haber).

**Aviso 2 – HTTP 200, duplicado.** TX-90013 ya estaba registrada en la base de datos, así que no se vuelve a aplicar:

```json
{"resultado": "duplicado", "transaccion": "TX-90013", "mensaje": "La transacción TX-90013 ya fue procesada; no se vuelve a registrar"}
```

El control funciona aunque la aplicación se reinicie, porque la búsqueda se hace en la base de datos. Además, la columna `transaction_id` de la tabla `payments` es única: si llegan dos avisos iguales al mismo tiempo, la base rechaza el segundo.

**Aviso 3 – HTTP 401, rechazado.**

```json
{"resultado": "rechazado", "mensaje": "Firma inválida: el aviso no se registra"}
```

La firma enviada corresponde al mismo aviso con monto **760000**, pero el contenido recibido dice **76000**. El monto fue alterado después de firmarse, así que el aviso se rechaza y no se registra ningún pago. Solo queda constancia en el historial de avisos como «rechazado». La factura CO-FE-2047 sigue Pendiente.

---

## Partes 3, 4 y 5

- Respuestas de infraestructura (Parte 3) y soporte técnico (Parte 4): [`docs/RESPUESTAS.md`](docs/RESPUESTAS.md)
- Explicación del código (Parte 5): [`docs/EXPLICACION_CODIGO.md`](docs/EXPLICACION_CODIGO.md)
- Convenciones de código usadas: [`docs/ESTANDARES_DE_DESARROLLO.md`](docs/ESTANDARES_DE_DESARROLLO.md)

---

## Estado de la entrega

**Completado:**

- Parte 1: conciliación con los cinco estados, pagos sin factura, totales por moneda, exportación a `resultado.csv`, carga desde la pantalla o por consola.
- Parte 2: endpoint con verificación de firma HMAC-SHA256, control de duplicados persistente, asiento contable, nuevo estado de la factura e historial de avisos en la base de datos.
- Parte 3: `Dockerfile` y `docker-compose.yml` (aplicación + PostgreSQL) y respuestas escritas.
- Partes 4 y 5: respuestas escritas.
- Validación de formatos y de archivos incorrectos.
- Formulario en la pantalla para enviar avisos de prueba.
- 34 pruebas automáticas.

**Pendiente o fuera de alcance:**

- No hay usuarios ni inicio de sesión en la pantalla. En producción iría detrás de un acceso autenticado (ver Parte 3).
- Los avisos de tipo «reembolso» se registran y afectan el estado de la factura, pero no generan el asiento contable de reverso.
- El plan de cuentas del asiento es referencial y se configura por variables de entorno (`ACCOUNT_DEBIT`, `ACCOUNT_CREDIT`).
- La comisión no viene en los avisos, por eso los pagos recibidos por aviso se registran con comisión 0.
- No se publicó en internet.

---

## Tecnología

- Python 3.12, Flask (servidor web) y SQLAlchemy (acceso a base de datos)
- PostgreSQL 16 con Docker; SQLite si se ejecuta sin Docker
- Gunicorn como servidor de producción dentro del contenedor
- pytest para las pruebas

## Estructura

```
app/
  __init__.py            crea la aplicación, la base y carga los datos iniciales
  config.py              configuración por variables de entorno
  database.py            conexión a la base de datos
  models.py              tablas
  routes.py              rutas HTTP y pantalla
  cli.py                 conciliación por consola
  services/
    csv_reader.py        lectura y limpieza de CSV
    reconciliation.py    reglas de conciliación y resultado.csv
    data_store.py        carga de archivos en la base y conciliación desde la base
    notices.py           avisos de pago: firma, duplicados, asiento
  templates/index.html   pantalla web
data/                    archivos del enunciado y avisos de prueba
tests/                   pruebas automáticas
docs/                    respuestas y documentación
```

## Herramientas de IA usadas

Se usó **Claude (Anthropic)** como asistente de programación. El detalle de para qué se usó y qué se corrigió está en la Parte 5.4 de [`docs/EXPLICACION_CODIGO.md`](docs/EXPLICACION_CODIGO.md#4-uso-de-ia).
