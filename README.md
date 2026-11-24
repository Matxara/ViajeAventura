# Viajes Aventura

Sistema de gestión para una agencia de viajes: destinos, paquetes turísticos, clientes y reservas.


## Preparar el entorno y ejecutar la prueba con SQLite (Git Bash en Windows)

Verificar herramientas:

   py --versión
   git --versión

Crear y activar el entorno virtual:

   py -m venv .venv
   source .venv/Scripts/activate

Instalar dependencias:

   python -m pip install -r requirements.txt

Probar la conexión:

   python src/main.py

Ejecutar la prueba automática (usa una base temporal y se puede repetir las veces que se quiera):

   python -m unittest discover -s tests -v

## Usar MySQL / MariaDB

Iniciar el servidor MySQL/MariaDB y crear la base de datos vacía. Por ejemplo, desde phpMyAdmin o el cliente de MySQL:

   CREATE DATABASE viajes_aventura CHARACTER SET utf8mb4;

En el archivo `.env`, reemplazar la configuración de SQLite por la de MySQL (ajustar el puerto, el usuario y la contraseña a su instalación):

   DB_ENGINE=mysql
   DB_HOST=localhost
   DB_PORT=3307
   DB_NAME=viajes_aventura
   DB_USER=root
   DB_PASSWORD=

Probar la conexión:

   python src/main.py

