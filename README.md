# Medical Note Organizer

Sistema web completo para analizar recetas, ordenes medicas y constancias simples a partir de PDF o imagen, usando LLM, salida estructurada validada, tool calling y un workflow agentic visible en la UI.

## Que incluye el repositorio

- `frontend/`: interfaz web en React + Vite.
- `backend/`: API en FastAPI y motor de analisis.
- `samples/`: archivos de prueba para caso claro, ambiguo y error controlado.
- `backend/requirements.txt`: dependencias del backend.
- `frontend/package.json`: dependencias del frontend.
- instrucciones de ejecucion en este `README.md`.

## Caso de uso elegido

Este proyecto implementa la opcion **C / Medical Note Organizer**.  
Analiza documentos medicos no clinicos como:

- recetas medicas
- ordenes medicas
- constancias simples

Los otros ejemplos del enunciado quedaron descartados a proposito para mantener el sistema enfocado en un solo producto real.

## Arquitectura

### Frontend

- Carga de archivos con drag & drop.
- Visualizacion del estado del procesamiento.
- Muestra resumen, dashboard de validacion, datos estructurados, advertencias, preguntas de aclaracion y `tool_trace`.

### Backend

- `POST /api/analyze`: recibe el archivo y devuelve el contrato exacto solicitado.
- `GET /api/health`: estado del servicio.
- Ingesta local para PDF e imagen.
- Orquestador que decide entre flujo OpenAI real o modo demo.

### Workflow agentic

1. La UI sube el archivo.
2. FastAPI valida formato y tamano.
3. `extract_document_payload` extrae texto, metadatos y previews del documento.
4. El agente analiza el contenido y usa tools.
5. Una etapa final valida la salida estructurada con Pydantic.
6. El backend decide si responde `success`, `needs_review` o `error`.
7. La UI presenta resultado y trazabilidad.

Si el archivo cargado no corresponde a una receta u orden medica, el sistema no lo valida como documento objetivo y lo marca con un mensaje claro de rechazo controlado.

## Tools utilizadas

El flujo usa herramientas explicitas, no solo funciones sueltas:

1. `extract_document_payload`
   - prepara texto, metadatos e imagenes del archivo
2. `normalize_prescription_entries`
   - normaliza medicamentos, frecuencia y via
3. `validate_prescription_consistency`
   - detecta campos faltantes, advertencias y ambiguedad
4. `generate_clarifying_questions`
   - construye preguntas de aclaracion cuando hacen falta datos

En el flujo OpenAI, las tres ultimas se exponen como **function tools** para que el modelo las invoque dentro del razonamiento.

## LLM utilizado

- Recomendado: `gpt-4.1-mini` via `OPENAI_MODEL`
- Configurable desde variables de entorno
- Si no hay `OPENAI_API_KEY`, el sistema entra en `DEMO_MODE`/modo local para poder probar la UI y el contrato sin bloquear el desarrollo

Para la entrega final y el video, lo correcto es ejecutarlo con la API real de OpenAI.

## Contrato de salida

La API devuelve exactamente estas llaves de primer nivel:

```json
{
  "status": "success",
  "document_type": "medical_document",
  "summary": "string",
  "extracted_data": {},
  "warnings": [],
  "needs_clarification": false,
  "clarifying_questions": [],
  "tool_trace": [
    {
      "tool": "string",
      "reason": "string",
      "success": true
    }
  ]
}
```

La validacion se hace con Pydantic y reglas adicionales:

- si `needs_clarification = true`, obliga minimo 2 preguntas
- si `status = success`, no puede pedir aclaracion
- si el archivo es invalido, devuelve `status = error`

## Como correr el backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Variables utiles:

- `OPENAI_API_KEY`
- `OPENAI_MODEL`
- `MAX_FILE_SIZE_MB`
- `DEMO_MODE`

## Como correr el frontend

```bash
cd frontend
npm install
npm run dev
```

Opcional:

```bash
echo "VITE_API_BASE_URL=http://127.0.0.1:8000" > frontend/.env
```

## Como ejecutar las pruebas

Usa los archivos ya incluidos en `samples/`:

```bash
cd backend
pytest
```

Las pruebas cubren exactamente los 3 escenarios pedidos:

1. caso claro -> `status = "success"`
2. caso ambiguo -> `status = "needs_review"`
3. error controlado -> `status = "error"`

## Ejemplos de uso

### Caso claro

- subir `samples/01-receta-clara.pdf`
- resultado esperado: `success`

### Caso ambiguo

- subir `samples/02-receta-ambigua.pdf`
- resultado esperado: `needs_review`
- el sistema debe mostrar al menos 2 preguntas

### Caso con error controlado

- subir `samples/03-archivo-invalido.txt`
- resultado esperado: `error`

### Caso con documento no medico

- subir `samples/04-documento-no-medico.pdf`
- resultado esperado: `needs_review`
- mensaje esperado: el documento no es una receta u orden medica valida y no se pudo validar

## Como evita inventar datos

- usa evidencia textual/visual como fuente primaria
- el prompt obliga al agente a no completar campos ausentes
- se ejecuta una validacion de consistencia antes de consolidar la respuesta
- si faltan datos clave, cambia a `needs_review`
- si el archivo no puede procesarse, responde `error` sin romper la app

## Estructura del repositorio

```text
.
├── backend
├── frontend
├── samples
└── README.md
```

## Nota para la entrega

Para Canvas debes subir un solo PDF con:

- link al video en Google Drive
- link al repositorio en GitHub

El video aun no esta incluido aqui porque primero se construyo el sistema completo. Cuando grabes, conviene mostrar exactamente los tres samples del repositorio para cumplir el rubro sin improvisar.
