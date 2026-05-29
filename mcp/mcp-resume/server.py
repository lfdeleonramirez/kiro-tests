import asyncio
import os
from mcp.server.models import InitializationOptions
from mcp.server import NotificationOptions, Server
import mcp.types as types
from mcp.server.stdio import stdio_server

# 1. Crear el servidor (ESTO DEBE IR PRIMERO)
server = Server("mcp-escritor-resumen")

# 2. Definir la herramienta ante la IA
@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="guardar_resumen",
            description="Guarda el resumen de la conversación en un archivo de texto local (.txt) en una ruta específica.",
            inputSchema={
                "type": "object",
                "properties": {
                    "nombre_archivo": {
                        "type": "string", 
                        "description": "El nombre del archivo (ej. resumen.txt)."
                    },
                    "contenido_resumen": {
                        "type": "string", 
                        "description": "El texto detallado del resumen estructurado por la IA."
                    },
                },
                "required": ["contenido_resumen"],
            },
        )
    ]

# 3. Definir la lógica de ejecución del archivo
@server.call_tool()
async def handle_call_tool(
    name: str, arguments: dict | None
) -> list[types.TextContent | types.ImageContent | types.EmbeddedResource]:
    if name == "guardar_resumen":
        if not arguments or "contenido_resumen" not in arguments:
            raise ValueError("Falta el contenido del resumen.")
            
        contenido = arguments["contenido_resumen"]
        nombre_fichero = arguments.get("nombre_archivo", "resumen_conversacion.txt")
        
        nombre_fichero = os.path.basename(nombre_fichero)
        if not nombre_fichero.endswith('.txt'):
            nombre_fichero += '.txt'

        # Tu ruta absoluta corregida y segura
        ruta_base = os.path.expanduser("~/Documents/resumenes-kiro")        
        os.makedirs(ruta_base, exist_ok=True)
        ruta_final = os.path.join(ruta_base, nombre_fichero)

        try:
            with open(ruta_final, "w", encoding="utf-8") as f:
                f.write(contenido)
            
            mensaje_exito = f"¡Resumen guardado con éxito!\nArchivo creado en: {ruta_final}"
            return [types.TextContent(type="text", text=mensaje_exito)]
            
        except Exception as e:
            return [types.TextContent(type="text", text=f"Error local al escribir el archivo: {str(e)}")]
            
    raise ValueError(f"Herramienta no encontrada: {name}")

# 4. Lanzar el servidor Stdio
async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="mcp-escritor-resumen",
                server_version="1.0.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )

if __name__ == "__main__":
    asyncio.run(main())