import { useEffect, useRef, useState, type DragEvent } from "react";

import { ProcessingStatus } from "./components/ProcessingStatus";
import { ResultPanel } from "./components/ResultPanel";
import { analyzeDocument } from "./lib/api";
import type { AnalysisResponse } from "./lib/types";

const ACCEPTED_TYPES = ".pdf,.png,.jpg,.jpeg,.webp";

function App() {
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const [activeStep, setActiveStep] = useState(0);
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (!loading) {
      return;
    }

    const timers = [
      window.setTimeout(() => setActiveStep(1), 400),
      window.setTimeout(() => setActiveStep(2), 1100),
      window.setTimeout(() => setActiveStep(3), 1900),
    ];

    return () => {
      timers.forEach((timer) => window.clearTimeout(timer));
    };
  }, [loading]);

  async function handleAnalyze() {
    if (!file) {
      setErrorMessage("Selecciona un archivo antes de procesar.");
      return;
    }

    setLoading(true);
    setErrorMessage("");
    setResult(null);
    setActiveStep(0);

    try {
      const data = await analyzeDocument(file);
      setActiveStep(3);
      setResult(data);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : "Ocurrio un error inesperado.");
    } finally {
      setLoading(false);
    }
  }

  function handleFileSelection(selectedFile: File | null) {
    setFile(selectedFile);
    setErrorMessage("");
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    const droppedFile = event.dataTransfer.files[0] ?? null;
    handleFileSelection(droppedFile);
  }

  return (
    <main className="app-shell">
      <section className="hero-card">
        <div className="hero-copy">
          <p className="eyebrow">Medical Note Organizer</p>
          <h1>Analiza recetas y órdenes médicas con IA y salida estructurada.</h1>
          <p>
            Este sistema recibe un PDF o imagen, ejecuta extracción, tool calling,
            validación y devuelve un JSON trazable listo para usar en software.
          </p>
        </div>
        <div className="hero-metrics">
          <div>
            <strong>Workflow</strong>
            <span>Agentic y explicable</span>
          </div>
          <div>
            <strong>Output</strong>
            <span>Validado con contrato fijo</span>
          </div>
          <div>
            <strong>Archivos</strong>
            <span>PDF, PNG, JPG y WEBP</span>
          </div>
        </div>
      </section>

      <section className="workspace">
        <div className="left-column">
          <section className="panel upload-panel">
            <div className="section-header">
              <p className="eyebrow">Carga de documento</p>
              <h2>Sube un archivo</h2>
            </div>

            <div
              className={`dropzone ${file ? "has-file" : ""}`}
              onDragOver={(event) => event.preventDefault()}
              onDrop={handleDrop}
              onClick={() => inputRef.current?.click()}
            >
              <input
                ref={inputRef}
                type="file"
                accept={ACCEPTED_TYPES}
                hidden
                onChange={(event) => handleFileSelection(event.target.files?.[0] ?? null)}
              />
              <p>{file ? file.name : "Arrastra aquí tu receta u orden médica"}</p>
              <span>{file ? `${Math.round(file.size / 1024)} KB` : "o haz clic para elegir un archivo"}</span>
            </div>

            <button type="button" className="primary-button" onClick={handleAnalyze} disabled={loading}>
              {loading ? "Procesando..." : "Analizar documento"}
            </button>

            {errorMessage ? <p className="error-banner">{errorMessage}</p> : null}
          </section>

          <ProcessingStatus activeStep={activeStep} loading={loading} />
        </div>

        <div className="right-column">
          <ResultPanel result={result} />
        </div>
      </section>
    </main>
  );
}

export default App;
