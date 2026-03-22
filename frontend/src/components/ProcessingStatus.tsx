const STEPS = [
  "Archivo recibido",
  "Extrayendo contenido",
  "Ejecutando workflow agentic",
  "Validando salida estructurada",
];

interface ProcessingStatusProps {
  activeStep: number;
  loading: boolean;
}

export function ProcessingStatus({ activeStep, loading }: ProcessingStatusProps) {
  return (
    <section className="panel panel-soft">
      <div className="section-header">
        <p className="eyebrow">Estado del procesamiento</p>
        <h2>Seguimiento del flujo</h2>
      </div>
      <div className="step-list">
        {STEPS.map((step, index) => {
          const status = loading
            ? index < activeStep
              ? "done"
              : index === activeStep
                ? "active"
                : "idle"
            : activeStep >= STEPS.length - 1
              ? "done"
              : "idle";

          return (
            <div key={step} className={`step-item step-${status}`}>
              <span className="step-dot" />
              <div>
                <strong>{step}</strong>
                <p>
                  {status === "active"
                    ? "En progreso..."
                    : status === "done"
                      ? "Completado"
                      : "Pendiente"}
                </p>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
