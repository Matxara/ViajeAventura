# Viajes Aventura

Sistema de gestión para una agencia de viajes: destinos, paquetes turísticos, clientes y reservas.
Proyecto del ramo TI3021 (Unidad 4), desarrollado en Python con base de datos SQLite o MySQL/MariaDB, según la configuración del archivo `.env`.

## Estructura por capas

```
viajes-aventura/
├── docs/               requerimientos y modelo físico
├── sql/                scripts SQL de las tablas (schema_sqlite.sql y schema_mysql.sql)
├── src/
│   ├── domain/         clases del negocio (destinos, paquetes, clientes, reservas) y errores
│   ├── persistence/    conexión a la base de datos, creación de tablas y acceso a datos
│   ├── services/       lógica de negocio y reglas
│   ├── presentation/   menús e interacción con el usuario
│   └── main.py         punto de entrada
├── tests/              pruebas repetibles
├── .env.example        plantilla de configuración
├── .gitignore
└── requirements.txt
```

Cada capa solo conoce a la que tiene debajo: `presentation` → `services` → `persistence`.
La conexión a la base de datos vive únicamente en `persistence`.

## Convención del proyecto

- Código Python y SQL en inglés.
- Mensajes al usuario en español.

## Preparar el entorno y ejecutar la prueba con SQLite (Git Bash en Windows)

1. Verificar herramientas:
   ```
   py --version
   git --version
   ```
2. Crear y activar el entorno virtual:
   ```
   py -m venv .venv
   source .venv/Scripts/activate
   ```
3. Instalar dependencias:
   ```
   python -m pip install -r requirements.txt
   ```
4. Crear el archivo de configuración local a partir de la plantilla:
   ```
   cp .env.example .env
   ```
   El archivo `.env` es local y no se sube al repositorio. Por defecto usa SQLite.
5. Probar solo la conexión:
   ```
   python src/main.py --check
   ```
   Resultado esperado: `Conexión exitosa: SQLite (viajes_aventura.db)`
6. Crear el administrador (una sola vez; pide nombre, correo y contraseña sin mostrarla):
   ```
   python src/main.py --create-admin
   ```
7. Usar la aplicación (crea las tablas si no existen y abre el menú de inicio de sesión):
   ```
   python src/main.py
   ```
8. Ejecutar las pruebas automáticas (usan una base temporal y se pueden repetir las veces que se quiera):
   ```
   python -m unittest discover -s tests -v
   ```

## Usar MySQL / MariaDB (por ejemplo WAMP)

1. Iniciar el servidor MySQL/MariaDB y crear la base de datos vacía. Por ejemplo, desde phpMyAdmin o el cliente de MySQL:
   ```
   CREATE DATABASE viajes_aventura CHARACTER SET utf8mb4;
   ```
2. En el archivo `.env`, reemplazar la configuración de SQLite por la de MySQL (ajustar el puerto, el usuario y la contraseña a su instalación):
   ```
   DB_ENGINE=mysql
   DB_HOST=localhost
   DB_PORT=3307
   DB_NAME=viajes_aventura
   DB_USER=root
   DB_PASSWORD=
   ```
3. Probar la conexión:
   ```
   python src/main.py --check
   ```
   Resultado esperado: `Conexión exitosa: MySQL (localhost:3307/viajes_aventura)`
4. Ejecutar `python src/main.py --create-admin` y luego `python src/main.py`: las tablas se crean solas con `sql/schema_mysql.sql` (también se puede ejecutar ese script a mano desde phpMyAdmin).

Para volver a SQLite basta con poner `DB_ENGINE=sqlite` en el `.env`.
Las pruebas automáticas (`python -m unittest discover -s tests -v`) no necesitan servidor MySQL: para ese motor verifican la configuración y los parámetros `%s` con una conexión simulada.

## CRUD de Destinos (Sprint 2)

Inicie sesión como administrador y elija **1. Gestión de destinos**:

| Opción | Qué hace |
|--------|----------|
| Registrar | Pide nombre, país, descripción (opcional) y costo por persona. Valida los datos y rechaza duplicados (mismo nombre y país). |
| Listar | Muestra identificador, nombre, país, costo y estado. Por defecto solo los activos; hay otra opción para ver también los retirados. |
| Modificar | Pide el identificador y cada dato; dejar vacío mantiene el valor actual. |
| Retirar o eliminar | Pide confirmación y aplica la política de abajo. |

**Política acordada para retirar:** si el destino ya está en algún paquete, no se borra: se marca como retirado (`active = 0`, con fecha en `retired_at`) para que no se ofrezca en nuevos viajes y los viajes anteriores conserven su información. Si ningún paquete lo usa, se elimina. La base de datos lo refuerza con una clave foránea `ON DELETE RESTRICT`.

Reparto por capas: `presentation/destination_menu.py` (entrada y mensajes) → `services/destination_service.py` (política y reglas) → `persistence/destination_repository.py` (SQL con parámetros) y `domain/destination.py` (validación de los datos).

Las tablas `packages` y `package_destinations` se crean mínimas para que la política funcione; se completan en el hito de paquetes.

## Flujo de trabajo con Git

- Nunca se hace push directo a `main`. Todo cambio entra por un pull request aprobado por el compañero.
- Nombre de rama: `prefijo/clave-jira-descripcion`, con prefijo `feature/`, `fix/` o `docs/`.
  Ejemplo: `feature/va-12-project-base`.
- Crear una rama y entrar en ella: `git switch -c feature/va-12-project-base`
- Volver a main: `git switch main`


## Acceso y permisos (Sprint 3)

- Todos los formularios validan cada dato apenas se escribe y vuelven a preguntar si es inválido; escribir `cancelar` en cualquier pregunta vuelve al menú.
- Los clientes se registran solos desde el menú de inicio (nombre, correo único y contraseña numérica de 1 a 4 dígitos).
- Los administradores **no** se registran desde el menú: se crean con `python src/main.py --create-admin`.
- Las contraseñas se guardan como hash `pbkdf2_sha256` con sal aleatoria (`domain/security.py`); nunca en texto plano.
- Si el correo o la contraseña fallan, el mensaje es el mismo (no revela si el correo existe).
- Cada servicio comprueba el usuario y su rol en cada acción (`services/permissions.py`), no solo el menú:

| Acción | Administrador | Cliente |
|--------|:---:|:---:|
| Gestionar destinos | ✅ | ❌ acceso denegado |
| Crear paquetes y programar salidas | ✅ | ❌ acceso denegado |
| Ver paquetes, salidas y disponibilidad | ✅ | ✅ |
| Reservar un paquete | ❌ solo clientes | ✅ |
| Ver sus propias reservas e historial | — | ✅ |
| Consultar todas las reservas | ✅ | ❌ acceso denegado |
| Registrar el avance del viaje | ✅ | ❌ acceso denegado |
| Consultar pasajeros por paquete, período y estado | ✅ | ❌ acceso denegado |
| Ver el avance de sus viajes | ✅ (de cualquier reserva) | ✅ (solo las suyas) |

## Paquetes y salidas

- Un **paquete** es un recorrido: al menos 2 destinos activos, sin repetir, en orden de visita (con noches opcionales). El costo por persona es la suma del costo de sus destinos. Un destino retirado no puede usarse en paquetes nuevos, pero los paquetes antiguos conservan su recorrido.
- Una **salida** es una fecha concreta del paquete con su propio precio y cupo (el precio por defecto es el costo del paquete). Reglas: término no anterior al inicio, precio y cupo mayores que cero, y una sola salida por paquete y fecha de inicio. Dos salidas del mismo paquete tienen cupos independientes.
- **Cupos disponibles** = cupo total − personas de las reservas confirmadas de esa salida.
- Fechas: se escriben `dd-mm-aaaa` (también se acepta `aaaa-mm-dd`).

Archivos nuevos: `domain/{user,security,package}.py`, `services/{auth_service,package_service,permissions}.py`, `persistence/{base_repository,user_repository,package_repository}.py`, `presentation/{app_menu,auth_menu,package_menu,common}.py`.


## Reservas

Un cliente con sesión iniciada elige **2. Reservar un paquete**: ve la oferta, indica el número de la salida, la cantidad de personas y el nombre y RUT o pasaporte de cada pasajero.

- **Cupos por salida:** se comprueban contra la salida elegida, no contra el paquete. Si piden más personas que cupos, la reserva se rechaza con un mensaje y no se guarda nada (RF-14). Ejemplo con 3 cupos: Ana reserva 2 → confirmada (queda 1); Pedro pide 2 → rechazada; luego otra persona pide 1 → confirmada (quedan 0).
- **Control en la base de datos:** el `INSERT` de la reserva incluye la comprobación de cupos, así que dos reservas simultáneas no pueden quedarse con los mismos cupos. La reserva y sus pasajeros se guardan en una sola transacción.
- **Condiciones contratadas:** la reserva guarda una copia del precio por persona y del total del día en que se hizo; no cambian si luego cambia la oferta.
- **Pasajeros:** al menos uno por reserva; el mismo documento no puede repetirse en una reserva ni estar dos veces en la misma salida (sí puede viajar en otra salida).
- **Salidas que ya comenzaron** no admiten reservas. Solo los clientes reservan (el administrador no).
- **Historial:** el cliente ve únicamente sus reservas (el servicio filtra por el usuario con sesión, no por un número que se escriba) y su detalle con los pasajeros. El administrador consulta todas las reservas con el nombre del cliente.

Archivos nuevos: `domain/booking.py`, `services/booking_service.py`, `persistence/booking_repository.py`, `presentation/booking_menu.py`.


## Seguimiento del viaje

Las etapas de un viaje son los destinos de su paquete, en el orden del recorrido. El avance se registra **por pasajero y por etapa**, porque el avance pertenece al viaje concreto de cada persona.

- **Administrador → 5. Seguimiento del viaje:** indica el número de reserva, elige un pasajero (o `T` para todos), la etapa y su nuevo estado: *Pendiente*, *En curso* o *Completada*. Con `T`, si el avance no corresponde a algún pasajero se informa cuál y los demás sí se registran.
- **Reglas del recorrido:** las etapas deben ir en orden (primero las completadas, luego una sola en curso y después las pendientes). No se puede completar ni iniciar una etapa si las anteriores no están completadas. Una etapa solo se puede devolver a pendiente si las siguientes no han avanzado. Solo se registra avance en reservas confirmadas y solo en etapas del paquete reservado.
- **Estado del viaje de cada pasajero** (se calcula, no se escribe): *Pendiente* si no hay avance, *Viajando* si alguna etapa está en curso o completada, *Viaje finalizado* si todas están completadas.
- **Fecha y responsable:** cada etapa guarda su último estado con la fecha y hora y el nombre del administrador que lo registró.
- **Cliente → 5. Ver avance de mi viaje** y administrador → **6. Ver avance de una reserva:** muestran cada pasajero con su estado y sus etapas. Un cliente solo puede ver sus propias reservas.
- Todo queda guardado en la tabla `stage_progress` y se recupera al reiniciar. La base de datos exige que la etapa pertenezca al recorrido del paquete.

Archivos nuevos: `domain/progress.py` (estados y regla de orden; `Passenger` en `domain/booking.py` calcula su estado), `services/progress_service.py`, `persistence/progress_repository.py`, `presentation/progress_menu.py`.


## Consulta de pasajeros (administrador)

Menú del administrador → **7. Consultar pasajeros**. Todos los filtros son opcionales (Enter = sin filtro) y se combinan:

| Filtro | Cómo se aplica |
|--------|----------------|
| Paquete | Pasajeros de las salidas de ese paquete |
| Período (desde / hasta) | Viajes cuyas fechas se cruzan con el período, incluyendo los extremos. Se puede dejar abierto uno de los dos |
| Estado del viaje | *Pendiente*, *Viajando* o *Viaje finalizado* (se calcula con el avance registrado) |

El resultado muestra reserva, pasajero, documento, paquete, fechas del viaje, estado y cliente, con un resumen de cuántos hay en cada estado. Solo incluye reservas confirmadas, y el estado siempre refleja el avance más reciente. Si no hay coincidencias lo dice con un mensaje; una fecha «desde» posterior a «hasta», un paquete inexistente o un estado inválido se rechazan con un mensaje claro.

Archivos nuevos: `services/report_service.py`, `presentation/report_menu.py` (la consulta SQL está en `persistence/progress_repository.py`).
