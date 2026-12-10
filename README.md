# Viajes Aventura

Sistema de gestión para una agencia de viajes: destinos, paquetes turísticos, clientes y reservas.
desarrollado en Python con base de datos SQLite o MySQL/MariaDB, según la configuración del archivo `.env`.

# Estructura por capas

Cada capa solo conoce a la que tiene debajo: `presentation` > `services` > `persistence`.
La conexión a la base de datos vive únicamente en `persistence`.

# Preparar el entorno y ejecutar la prueba con SQLite (Git Bash en Windows)

1. Verificar herramientas:

   py --version
   git --version

2. Crear y activar el entorno virtual:

   py -m venv .venv
   source .venv/Scripts/activate

3. Instalar dependencias:

   python -m pip install -r requirements.txt

4. Crear el archivo de configuración local a partir de la plantilla:

   cp .env.example .env

5. Usar la aplicación:

   python src/main.py --create-admin

   python src/main.py

# Usar MariaDB

1. Iniciar el servidor MariaDB y crear la base de datos vacía "viajes_aventura"

   CREATE DATABASE viajes_aventura CHARACTER SET utf8mb4;

2. En el archivo `.env`, reemplazar la configuración de SQLite por la de MariaDB

   DB_ENGINE=mysql
   DB_HOST=localhost
   DB_PORT=3307
   DB_NAME=viajes_aventura
   DB_USER=root
   DB_PASSWORD=

3. Probar la conexión:

   python src/main.py --check

4. Ejecutar `python src/main.py`

