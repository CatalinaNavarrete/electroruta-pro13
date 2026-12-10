Proyecto Integrado (TIHV43) — EVA 3: Implementación, despliegue y pruebas
INACAP · Sección P14-C2 · Grupo G05 · Encargo PRO-13
Integrantes: Ignacio Cancino Valenzuela y Catalina Navarrete Lobos
Docente: Edgar Antonio López Riquelme
Versión de entrega: EVA 3 · diciembre de 2026
1. Sistema en funcionamiento
- Aplicación pública: https://electroruta-pro13.onrender.com/
- Repositorio: https://github.com/CatalinaNavarrete/electroruta-pro13
- Rama de entrega: main
- Commit evaluado: identificar el SHA exacto de main al momento de entregar con git rev-parse HEAD y registrarlo en la portada o formulario de entrega. No usar un SHA anterior si se actualiza el repositorio.
ElectroRuta es una plataforma web de simulación de la gestión de estaciones de carga de vehículos eléctricos. Centraliza inventario, disponibilidad, estados operativos, sesiones, tarifas, incidencias e indicadores. No controla cargadores físicos ni procesa pagos reales.
2. Funcionalidades
Módulo	Función
C01 · Inventario	Estaciones, cargadores, conectores y tarifas por estación.
C02 · Estados	Estados disponible, en uso, fuera de servicio y en reparación; actualización manual y por API.
C03 · Disponibilidad pública	Consulta de cargadores por estación sin inicio de sesión.
C04 · Sesiones	Apertura y cierre de sesiones, mediciones simuladas, kWh, tarifa aplicada y cobro cero ante fallas.
C05 · Indicadores	Sesiones, kWh, disponibilidad, utilización, ranking y filtros de período.
C06 · Incidencias	Registro y seguimiento del estado de atención de fallas.
C07 · Seguridad y auditoría	Roles, control de permisos en el servidor y trazabilidad de cambios.
Historial de eventos	Registro de eventos en MongoDB y cola de reintentos respaldada en PostgreSQL.


3. Arquitectura
- Aplicación: Python 3.12, Django 6.1, plantillas HTML y Bootstrap 5.
- Datos relacionales: PostgreSQL en Supabase: inventario, usuarios, tarifas, sesiones, incidencias, auditoría y cola de eventos.
- Datos no relacionales: MongoDB Atlas, base electroruta, colección eventos_estacion.
- Despliegue: Render Web Service, Gunicorn, WhiteNoise y HTTPS.
- Simulador: script Python independiente que envía eventos JSON a la API mediante una clave en el encabezado X-API-Key.
La base relacional es la fuente de los estados y sesiones. Los eventos destinados a MongoDB se respaldan en PostgreSQL para permitir reintentos si la base documental no está disponible.
4. Requisitos para instalación local
- Python 3.12 y Git.
- Acceso autorizado a una base PostgreSQL y a MongoDB Atlas.
- Variables de entorno privadas: nunca subir contraseñas ni archivos .env a GitHub.
