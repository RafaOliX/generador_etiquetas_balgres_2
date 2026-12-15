# Guia del servidor con el menu

## Abrir
- Por escritorio remoto: doble clic en el acceso directo "Balgres" y aceptar la elevacion.
- Por SSH desde WSL (si esta habilitado): escribir `balgres`.

## Que opcion usar
| Situacion | Opcion |
|---|---|
| Revisar que todo este bien | 1 |
| Cuantas etiquetas y bloques hay | 2 |
| Ver si la PC esta enviando | 3 (200 bien, 401 token, 409 conflicto) |
| El validador muestra un error | 4, despues 6 |
| Antes de cualquier cambio | 5 |
| Hice git push desde WSL | 7 |
| Continuar la secuencia desde un numero mayor | 8 (despues, OPERACION.md 15.3 en cada PC) |

Si algo no se resuelve: docs/OPERACION.md seccion 4. No borrar servidor.db.
