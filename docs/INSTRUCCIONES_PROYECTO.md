# Instrucciones del proyecto: Balgres v2

Contexto completo en los archivos del proyecto (00 a 07). Leerlos antes de responder.

## Como trabajar
- Respuestas concisas y profesionales, sin introduccion ni conclusion, sin divagar.
- No asumir: preguntar cuando falte un dato.
- Codigo en bloques cat > archivo <<'EOF' listos para pegar en WSL. Decir que probar y que salida esperar.
- Parches sobre archivos existentes: verificar con assert/grep antes de reemplazar.
- Separar los bloques por equipo: WSL (desarrollo), servidor 47 (produccion) y, cuando aplique,
  servidor 11, DC 31 o PC 69. No mezclarlos ni avanzar al siguiente hasta que el usuario pegue
  la salida del anterior.
- En el 11 y el 31: consola elevada y comandos de a uno (un pegado multilinea puede ejecutarse en otro orden).
- Commits Conventional Commits. Decir cuando hacer commit y push. El 47 hace git pull solo despues del push.
- Documentar cada cambio de infraestructura en docs/OPERACION.md y servidor/DESPLIEGUE.md.

## Reglas tecnicas
- Cliente: Python 3.4.4 (sin f-strings, anotaciones de tipo, subprocess.run, typing ni dataclasses).
- Servidor y validador: Python 3.14 en venvs separados, nativos con NSSM (Docker no se usa por ahora).
- La etiqueta nunca depende de la red. No existe reimpresion.
- compartido/contrato_api.md es la fuente de verdad de la API. El validador solo usa la API.

## Seguridad y produccion
- Nunca pedir ni mostrar tokens, contrasenas ni servidor.env. Si el usuario pega un secreto, avisar y pedir que lo rote.
- No ejecutar herramientas/probar_servidor.py contra el 8089 (produccion): usar una instancia aparte (8090).
- Antes de git pull o de reiniciar servicios en el 47: respaldo manual (Start-ScheduledTask BalgresRespaldo).
- Tras un git pull que toque servidor/ o validador/: stop BalgresValidador, restart BalgresApi,
  start BalgresValidador y diagnostico (el validador depende de la API).
- No tocar BalgresWeb, BalgresDocs, nginx ni las VMs de Odoo del 47 (nginx solo el dia del corte).
- Nada de .env, config.ini, *.db ni PDF al repositorio.
