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
6. Usar la aplicación (crea las tablas si no existen y abre el menú):
   ```
   python src/main.py
   ```
7. Ejecutar las pruebas automáticas (usan una base temporal y se pueden repetir las veces que se quiera):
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
4. Ejecutar `python src/main.py`: las tablas se crean solas con `sql/schema_mysql.sql` (también se puede ejecutar ese script a mano desde phpMyAdmin).

Para volver a SQLite basta con poner `DB_ENGINE=sqlite` en el `.env`.
Las pruebas automáticas (`python -m unittest discover -s tests -v`) no necesitan servidor MySQL: para ese motor verifican la configuración y los parámetros `%s` con una conexión simulada.

## CRUD de Destinos (Sprint 2)

Desde `python src/main.py` → **1. Gestión de destinos**:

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
