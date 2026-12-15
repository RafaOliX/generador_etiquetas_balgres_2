# Guia rapida

| Necesito | Donde / como |
|---|---|
| Token | 47: C:\Balgres\secretos\servidor.env. PC XP: config.ini. No pegarlo en chats |
| Algo falla en el servidor | 47: herramientas\diagnostico_servidor.ps1, luego OPERACION.md seccion 4 |
| Algo falla en la PC XP | data\logs\cliente.log, en la carpeta del programa |
| Compilar el cliente | WSL: bash herramientas/compilar.sh |
| Actualizar el 47 | commit y push en WSL; luego OPERACION.md seccion 10 |
| Buscar cualquier tema | WSL: grep -ni "palabra" docs/*.md servidor/DESPLIEGUE.md |

Antes de tocar produccion: respaldo. Ante la duda, no borrar data\ ni servidor.db.
