# Portal Académico

Portal de demostración para la asignatura de Aplicaciones Distribuidas, con inicio y cierre de sesión en Keycloak, un panel privado con material de la práctica y un reporte de seguimiento reservado para el rol de coordinador.

## Tecnologías

- **Python, Flask y Jinja** para manejar las rutas y generar la interfaz
- **Keycloak** para autenticar al usuario y administrar sus roles
- **Authlib** para OpenID Connect mediante el flujo de código de autorización con PKCE
- **SQLite** para guardar las sesiones del portal en el servidor
- **Gunicorn y Docker Compose** para ejecutar el portal y Keycloak en contenedores

## Configurar el proyecto

1. Instala Docker Desktop o Docker Engine con el complemento Docker Compose, inicia el motor de Docker y abre una terminal en la carpeta que contiene el archivo de Compose.

   ```bash
   docker version
   docker compose version
   ```

2. Copia la configuración de ejemplo.

   **PowerShell**

   ```powershell
   Copy-Item .env.example .env
   ```

   **Bash**

   ```bash
   cp .env.example .env
   ```

3. Abre el archivo de configuración que acabas de crear y cambia los tres valores que empiezan por `cambiar-`, usa valores aleatorios distintos y conserva los puertos indicados si están libres.

   | Variable | Valor esperado |
   | --- | --- |
   | `SESSION_SECRET` | Secreto para firmar la cookie del portal, se recomiendan 64 caracteres hexadecimales |
   | `OIDC_CLIENT_SECRET` | Secreto compartido entre el portal y Keycloak, se recomiendan otros 64 caracteres hexadecimales |
   | `KEYCLOAK_ADMIN_PASSWORD` | Contraseña local para el usuario `admin` de la consola de Keycloak |
   | `APP_PORT` | Puerto local del portal, por defecto `18085` |
   | `KEYCLOAK_PORT` | Puerto local de Keycloak, por defecto `18086` |

   Puedes generar un valor hexadecimal con cualquiera de estos comandos y repetirlo para cada secreto.

   ```powershell
   [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32)).ToLowerInvariant()
   ```

   ```bash
   openssl rand -hex 32
   ```

## Levantar el portal con Docker

1. Construye y arranca los servicios desde la misma carpeta.

   ```bash
   docker compose config --quiet
   docker compose up --build -d
   docker compose ps
   ```

2. Revisa los registros de Keycloak, el primer arranque puede tardar mientras importa el entorno académico y prepara su base local.

   ```bash
   docker compose logs -f keycloak
   ```

3. Cuando Keycloak indique que está escuchando, abre el portal en el navegador y selecciona **Iniciar sesión**.

   [Portal Académico](http://localhost:18085) · [Consola de Keycloak](http://localhost:18086)

Si cambias un puerto antes del primer arranque, abre el enlace usando el nuevo valor y conserva el nombre `localhost`, ya que las direcciones de retorno de OpenID Connect se importan con ese nombre.

## Probar usuarios y roles

| Cuenta de prueba | Usuario | Contraseña | Acceso |
| --- | --- | --- | --- |
| Estudiante | `estudiante` | `EstudianteDemo2026!` | Panel y material de la práctica |
| Coordinador | `coordinador` | `CoordinadorDemo2026!` | Panel, material y reporte de seguimiento |

1. Inicia sesión como estudiante y verifica que el panel muestra el material de la práctica.
2. Abre [el reporte por su dirección directa](http://localhost:18085/coordinacion) con la misma cuenta y comprueba que el servidor devuelve un error HTTP 403.
3. Cierra sesión y vuelve a iniciar sesión como coordinador, luego abre **Coordinación** o **Abrir reporte de seguimiento** para ver la tabla de entregas de ejemplo.
4. Cierra sesión de nuevo y abre [el panel privado](http://localhost:18085/panel) para comprobar que el navegador vuelve al formulario de Keycloak.

El servidor lee los roles del token de identidad validado y guarda los datos de la sesión durante treinta minutos, cuando se cierra la sesión se elimina ese registro y se termina también la sesión en Keycloak.

## Capturas de la ejecución

### Portada del portal

![Portada con el enlace Iniciar sesión](capturas/01-portada.png)

### Formulario de inicio de sesión de Keycloak

![Formulario de Keycloak para escribir el usuario o correo y la contraseña](capturas/02-keycloak.png)

### Panel privado de estudiante

![Panel de la cuenta de estudiante con el material de la práctica](capturas/03-panel-estudiante.png)

### Acceso denegado a un estudiante

![Respuesta HTTP 403 al abrir el reporte de coordinación con el rol de estudiante](capturas/04-acceso-denegado.png)

### Reporte privado de coordinador

![Reporte de entregas que puede consultar la cuenta de coordinador](capturas/05-reporte-coordinador.png)

### Sesión cerrada

![Portada con el mensaje de confirmación del cierre de sesión](capturas/06-sesion-cerrada.png)

## Detener el entorno

Usa el siguiente comando para detener los contenedores y conservar los datos de Keycloak en el volumen de Docker.

```bash
docker compose down
```

Keycloak importa el entorno académico la primera vez, si luego cambias el puerto del portal o el secreto del cliente, actualiza las direcciones de retorno o el secreto en la consola de Keycloak para que coincidan con la configuración del portal.

El entorno usa las cuentas de ejemplo, los puertos publicados solo en la interfaz local y el modo de desarrollo de Keycloak para la práctica.
