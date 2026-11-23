# Viajes Aventura

Sistema de gestión para una agencia de viajes: destinos, paquetes turísticos, clientes y reservas.
Proyecto del ramo TI3021 (Unidad 4), desarrollado en Python con base de datos SQLite o MySQL/MariaDB, según la configuración del archivo `.env`.

## Estructura por capas

```
viajes-aventura/
├── docs/               requerimientos y modelo físico
├── src/
│   ├── domain/         clases del negocio (destinos, paquetes, clientes, reservas)
│   ├── persistence/    conexión a la base de datos y acceso a datos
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
5. Probar la conexión:
   ```
   python src/main.py
   ```
   Resultado esperado: `Conexión exitosa: SQLite (viajes_aventura.db)`
6. Ejecutar la prueba automática (usa una base temporal y se puede repetir las veces que se quiera):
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
   python src/main.py
   ```
   Resultado esperado: `Conexión exitosa: MySQL (localhost:3307/viajes_aventura)`

Para volver a SQLite basta con poner `DB_ENGINE=sqlite` en el `.env`.
La prueba automática (`python -m unittest discover -s tests -v`) no necesita servidor MySQL: para ese motor verifica la configuración con una conexión simulada.

## Flujo de trabajo con Git

- Nunca se hace push directo a `main`. Todo cambio entra por un pull request aprobado por el compañero.
- Nombre de rama: `prefijo/clave-jira-descripcion`, con prefijo `feature/`, `fix/` o `docs/`.
  Ejemplo: `feature/va-12-project-base`.
- Crear una rama y entrar en ella: `git switch -c feature/va-12-project-base`
- Volver a main: `git switch main`
