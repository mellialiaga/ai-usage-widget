# Instalación en Windows (resumen en castellano)

1. Instalá Python 3.10 o más nuevo desde python.org (dejá tildado "tcl/tk", viene tildado) o desde Microsoft Store.
2. Bajá el repo (Code → Download ZIP) y descomprimilo en una carpeta fija, por ejemplo `C:\Tools\ai-usage-widget`.
3. Abrí PowerShell en esa carpeta y corré:

   ```powershell
   python install.py
   ```

   Conecta la barra de estado de Claude Code (antes guarda una copia de `settings.json`) y hace que el widget arranque con Windows.
4. Doble clic en `widget.pyw`.
5. Mandá un mensaje en Claude Code (y en Codex si lo usás). En 30 segundos aparecen los números.

- Ver qué quedó instalado: `python install.py --status`
- Sin arranque automático: `python install.py --no-startup`
- Deshacer todo: `python install.py --uninstall`

El widget no pide ni guarda contraseñas, cookies ni tokens. Solo lee lo que Claude Code y Codex ya escriben en tu PC.
