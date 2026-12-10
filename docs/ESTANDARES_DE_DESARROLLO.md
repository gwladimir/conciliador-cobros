# Estándares de desarrollo

Este documento describe las convenciones aplicadas en el proyecto para mantener un código ordenado, legible y fácil de mantener.

## 1. Prioridad

1. Los requisitos del enunciado (lenguaje, base de datos, framework, formato de entrega).
2. La convención oficial del lenguaje (PEP 8 en Python, PSR-12 en PHP, convenciones de Microsoft en C#, etc.).
3. Las reglas de este documento.

## 2. Código

- Identificadores (variables, funciones, clases, tablas, columnas) en inglés.
- Mensajes al usuario, docstrings y documentación en español.
- Docstring de una línea en cada función y clase pública.
- Sin comentarios dentro del cuerpo de las funciones: el código debe explicarse por sí mismo.
- Funciones de máximo 30 líneas y con una sola responsabilidad.
- Sin métodos envoltorio triviales ni ramas `pass` innecesarias.
- Sin valores de negocio fijos en el código: van en constantes o en configuración (`.env`).
- Sin `print()`: se usa `logging`, con formato `%s`.
- SQL siempre parametrizado.

## 3. Arquitectura

- Controladores o rutas delgados: leer la petición, validar, llamar al servicio y devolver la respuesta.
- La lógica de negocio vive en la capa de servicios.
- El acceso a datos vive en repositorios o modelos.
- Errores de negocio o de datos: respuesta 4xx con mensaje claro.
- Errores inesperados: respuesta 500 y registro en el log.

## 4. Etiquetas de sección

Se incluyen solo las secciones con contenido, siempre en este orden:

```python
# ------------------------------------------------------------
# CONSTANTS
# ------------------------------------------------------------
```

| Orden | Etiqueta | Contenido |
|---|---|---|
| 1 | CONSTANTS | Valores fijos de la clase |
| 2 | INIT | Constructor y valores iniciales |
| 3 | PROPERTIES | Valores calculados |
| 4 | VALIDATIONS | Validaciones de datos |
| 5 | CRUD METHODS | Crear, leer, actualizar, eliminar |
| 6 | BUSINESS METHODS | Lógica de negocio |
| 7 | PRIVATE HELPERS | Funciones internas de apoyo |
| – | COLUMNS | Campos de los modelos de base de datos |

- Archivos de rutas: `ROUTES`, `ERROR HANDLERS`.
- Archivos de pruebas: `FIXTURES`, `TESTS - <FUNCIONALIDAD>`.

## 5. Estructuras de control

- Retorno temprano en lugar de anidar; máximo dos niveles de anidación.
- `.get()` con valor por defecto para evitar `if` anidados.
- Comprensiones con nombres cortos cuando caben en una línea legible.
- `next(..., None)` con `is not None` cuando el valor puede ser cero.
- `any()` y `all()` en lugar de bucles con bandera.
- Diccionario de funciones en lugar de cadenas largas de `if/elif`.
- `is None` / `is not None`; nunca `== None` ni `== True`.
- `enumerate()` y `zip()` en lugar de `range(len(...))`.
- `try/except` acotado a la línea que puede fallar y con la excepción específica.

## 6. Pruebas

- Pruebas automáticas de los casos principales y de los casos borde (vacíos, ceros, duplicados, datos inválidos).
- Todas las pruebas en verde antes de entregar.

## 7. Facilidad de uso

- Arranque con un solo comando (`iniciar.bat` en Windows, `iniciar.sh` en Linux/Mac).
- Base de datos SQLite por defecto, salvo que se requiera otra.
- Datos de ejemplo cargados al iniciar.
- Versiones fijas en `requirements.txt`.
- Mensajes de error claros y en español.

## 8. Control de versiones

- Commits pequeños por etapa, en inglés y en formato convencional: `feat:`, `fix:`, `test:`, `docs:`, `refactor:`.
- Sin archivos generados ni entornos virtuales en el repositorio.

## 9. Documentación

El README incluye:

- Qué hace el sistema y cómo usarlo, para cualquier persona.
- Qué se hizo, por qué se hizo así y pruebas realizadas.
- Requisitos, instalación, ejecución y estructura del proyecto, para el evaluador técnico.
