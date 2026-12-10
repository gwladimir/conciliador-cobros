# Respuestas – Partes 3 y 4

## Parte 3: infraestructura y arquitectura

### Contenedor

`docker-compose.yml` levanta dos servicios: `db` (PostgreSQL 16, con datos en un volumen persistente) y `app` (la aplicación con Gunicorn, que espera a que la base esté lista antes de arrancar).

Comando:

```bash
docker compose up --build
```

### 1. Despliegue para el grupo

**Dónde.** En la nube, en una región de Sudamérica (AWS São Paulo o Azure Brasil), con latencia similar desde Quito, Bogotá y Lima. Para unas 35 personas basta un servidor virtual pequeño con Docker y la base en un servicio administrado (Amazon RDS o Azure Database for PostgreSQL), con respaldos y parches automáticos.

**HTTPS.** Un proxy inverso (Nginx o Caddy) delante de la aplicación, con certificado gratuito de Let's Encrypt y renovación automática. HTTP redirige siempre a HTTPS.

**Usuarios.** Inicio de sesión con las cuentas corporativas (Microsoft Entra ID / Office 365) y doble factor obligatorio. Roles mínimos: consulta (gerencia), operación (contabilidad de cada país) y administración (tecnología).

**Red.**
- Solo los puertos 443 (y 80 para redirigir) abiertos al público. La base de datos sin acceso desde internet, únicamente desde el servidor de la aplicación.
- El endpoint de avisos `/api/avisos` abierto solo a las IP de la pasarela, si el proveedor las publica, además de la verificación de firma.
- Administración del servidor por VPN o SSH con llave, nunca con contraseña.

**Clave secreta de la pasarela.** Nunca en el código ni en el repositorio: en el gestor de secretos del proveedor (AWS Secrets Manager o Azure Key Vault), entregada a la aplicación como variable de entorno, como ya hace este proyecto con `WEBHOOK_SECRET`. Solo tecnología accede al gestor, y la clave se rota si hay sospecha de filtración o sale alguien que la conocía.

### 2. Respaldos

**Qué se respalda.**
1. La base de datos completa (facturas, pagos, avisos e historial).
2. La configuración: `docker-compose.yml`, variables de entorno (sin secretos en texto plano) y la configuración del proxy.
3. El código ya está en el repositorio Git, que también cuenta como respaldo.

**Cada cuánto.**
- Respaldo completo diario de la base (`pg_dump`), en la madrugada.
- Respaldo continuo de las transacciones (archivado de WAL o la recuperación a un punto en el tiempo del servicio administrado), para poder volver a cualquier minuto de los últimos 7 días. Los pagos entran a toda hora y perder un día de avisos no es aceptable.
- Retención: 7 diarios, 4 semanales y 12 mensuales.

**Dónde.** Fuera del servidor y en otra región, en un almacenamiento de objetos (Amazon S3 o Azure Blob) cifrado y con bloqueo contra borrado (inmutable), para que un ransomware o un error humano no pueda eliminarlos. La regla es 3-2-1: tres copias, en dos medios distintos y una fuera del sitio.

**Cómo comprobar que sirve.**
1. Un proceso automático semanal restaura el último respaldo en una base temporal.
2. Comprueba que la restauración termine sin errores y compara conteos con producción (facturas, pagos y avisos) y la suma de montos por moneda.
3. Levanta la aplicación contra esa base y revisa que `/health` y la conciliación respondan.
4. Si algo falla, envía una alerta por correo.
5. Una vez por trimestre, una restauración completa manual cronometrada, para saber cuánto tarda realmente recuperar el servicio.

Un respaldo que nunca se ha restaurado no está comprobado.

### 3. Odoo o desarrollo propio

**Recomendación: construir el ERP sobre Odoo Community** e integrar el módulo de logística existente, no construirlo desde cero ni tomar ese módulo como base.

**Por qué:**
- **Tiempo:** en 4 meses y con una sola persona no es realista construir contabilidad, facturación, compras, inventario y nómina desde cero. Odoo ya los trae probados.
- **Multiempresa y multimoneda:** maneja las 7 empresas en una sola base, con USD, COP y PEN, consolidación y operaciones entre empresas.
- **Localización:** existen localizaciones para Ecuador, Colombia y Perú (plan de cuentas, impuestos, factura electrónica).
- **Una sola persona:** configura y adapta en lugar de mantener un sistema propio, y si se va, es más fácil encontrar reemplazo con experiencia en Odoo.
- **Costo:** Community no cobra licencia por usuario.

**El módulo de logística:** no tiene contabilidad ni facturación, así que construir sobre él sería desarrollar desde cero. Lo analizaría: si Odoo Inventario cubre lo mismo, migraría sus datos y lo retiraría; si tiene procesos propios valiosos, lo integraría por API o lo pasaría a un módulo de Odoo.

**Plan:** empresa piloto en Ecuador los dos primeros meses, Colombia y Perú en el tercero, y capacitación y salida en vivo en el cuarto.

**Riesgos:**
1. **Facturación electrónica** (SRI, DIAN, SUNAT): en Community algunas localizaciones son de la comunidad o requieren proveedor. La validaría el primer mes con una factura real por país.
2. **Dependencia de una sola persona:** documentar, código en repositorio, respaldos automáticos y un partner de Odoo para soporte puntual.
3. **Querer personalizar todo:** adaptar procesos a Odoo y desarrollar solo lo que diferencie al negocio, en módulos propios para poder actualizar de versión.
4. **Plazo ajustado y datos sucios:** salir por etapas y limpiar clientes, productos y saldos antes de migrarlos.

## Parte 4: soporte técnico

### 1. Persona nueva en Lima mañana

1. Confirmar con Talento Humano los datos de la persona: nombre completo, cargo, área, jefe directo, empresa (Sudcorp Perú) y fecha de ingreso.
2. Revisar en el centro de administración de Microsoft 365 que haya una licencia disponible del plan que use el grupo (por ejemplo, Business Standard o Business Premium). Si no la hay, comprarla hoy.
3. Crear el usuario con el formato estándar de correo (por ejemplo `nombre.apellido@sudcorp.com`), ubicación Perú, y asignarle la licencia. Así queda creado el buzón de Outlook.
4. Agregarlo a los grupos de su área (listas de correo, Teams, carpetas de SharePoint) para que tenga solo los accesos que necesita su cargo.
5. Generar una contraseña temporal segura, marcada para cambiarse en el primer inicio de sesión. Entregarla por un canal distinto al correo: en persona a través del jefe o por teléfono.
6. Dejar la autenticación multifactor (MFA) obligatoria, con Microsoft Authenticator en el celular. Si el grupo tiene acceso condicional, aplicarlo también.
7. Preparar el equipo: Windows actualizado, antivirus, cifrado de disco (BitLocker), Office instalado, impresora de la oficina y equipo registrado en Intune si existe.
8. Mañana, en una llamada corta de 15 minutos: primer inicio de sesión, cambio de contraseña, registro del MFA, configuración de Outlook y Teams en el celular, y pautas básicas de seguridad (cómo reconocer correos sospechosos y a quién reportar).
9. Registrar el alta en el inventario de usuarios y licencias.

### 2. Computadora lenta desde ayer y que a veces no imprime en Quito

Se revisa del problema más simple y probable al más complejo, empezando por la pregunta clave: **¿qué cambió ayer?**

1. **Preguntar al usuario:** qué cambió ayer (una actualización, un programa nuevo, si se movió de puesto o se cambió un cable), si la lentitud es al encender o todo el día, y si al no imprimir aparece algún mensaje. También preguntar si a otros compañeros les pasa lo mismo con la impresora: eso separa un problema del equipo de uno de la red o de la impresora.
2. **Conexión remota** (con su permiso) y **Administrador de tareas:** ver qué proceso consume CPU, memoria o disco. Los sospechosos típicos son una actualización de Windows a medias, el antivirus escaneando, OneDrive sincronizando o un programa instalado ayer.
3. **Disco:** espacio libre (con menos del 10% libre el equipo se pone lento) y estado del disco (SMART). Un disco que empieza a fallar explica lentitud intermitente.
4. **Actualizaciones de Windows:** ver si hay una pendiente de reinicio o una instalada ayer. Reiniciar el equipo. Si la actualización causó el problema, desinstalarla.
5. **Programas al inicio** y **programas instalados recientemente:** desactivar o quitar lo que no corresponda.
6. **Antivirus:** escaneo completo. Si hay procesos desconocidos, aislar el equipo de la red y escalar como incidente de seguridad.
7. **Impresora, por separado:**
   1. Ver si la impresora está encendida, con papel y en línea, y si otros pueden imprimir.
   2. Revisar la cola de impresión: borrar trabajos atascados y reiniciar el servicio «Cola de impresión».
   3. Comprobar la conexión: hacer ping a la IP de la impresora. Si responde a veces sí y a veces no, puede ser un cable, el wifi o un conflicto de IP; asignarle una IP fija o una reserva en el DHCP.
   4. Reinstalar o actualizar el controlador de la impresora.
8. **Red:** si las dos cosas fallan a la vez, revisar la conexión del equipo (cable o wifi, velocidad, pérdida de paquetes), porque una red inestable explica a la vez la lentitud y la impresión intermitente.
9. **Si nada de lo anterior lo resuelve:** revisar el Visor de eventos de Windows y, como último recurso, respaldar sus archivos y reinstalar el sistema.
10. **Cerrar el caso:** confirmar con el usuario que funciona y registrar la causa y la solución para la próxima vez.

### 3. Clic en un enlace sospechoso y contraseña escrita (contabilidad)

Se trata como incidente de seguridad. La prioridad es sacar al atacante antes de que use la contraseña.

1. **Minuto 0–5. Tranquilizar a la persona** y pedirle que no borre el correo y no cierre nada. Que haya avisado rápido es lo correcto.
2. **Minuto 5–10. Cambiar la contraseña** de la cuenta desde el centro de administración de Microsoft 365 y **cerrar todas las sesiones abiertas** («Revocar sesiones»), para que el atacante pierda el acceso aunque ya haya entrado.
3. **Revisar el MFA** de la cuenta: que no haya métodos nuevos registrados por el atacante (otro celular u otra app). Si los hay, eliminarlos y volver a registrar el de la persona.
4. **Revisar los inicios de sesión** de las últimas horas (registros de Entra ID): accesos desde otros países o IP desconocidas.
5. **Revisar el buzón:** reglas de reenvío o de borrado automático creadas por el atacante, correos enviados desde la cuenta en la última hora y permisos delegados. Eliminar lo que no sea de la persona.
6. **Si usaba esa misma contraseña en otros sistemas** (banca, ERP, pasarela de pagos, portal del SRI), cambiarla en todos. Por ser de contabilidad, **avisar de inmediato a la gerencia y al banco** para vigilar o bloquear transferencias inusuales y no aprobar pagos pedidos por correo sin confirmarlos por teléfono.
7. **Equipo:** si el enlace descargó algún archivo, desconectar la computadora de la red y hacer un escaneo completo del antivirus antes de que vuelva a usarla.
8. **Bloquear al remitente y el enlace** en el filtro de correo, y buscar si el mismo correo llegó a otras personas para eliminarlo de todos los buzones.
9. **Avisar al resto del personal** con un mensaje corto: llegó este correo, no abrirlo y reportar si alguien hizo clic.
10. **Registrar el incidente:** hora, qué se encontró y qué se hizo. Después de la primera hora: verificar que la persona tenga MFA, que la cuenta no muestre actividad rara en los días siguientes, y reforzar la capacitación contra phishing.
