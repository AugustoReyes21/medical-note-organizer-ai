import type { AnalysisResponse } from "../lib/types";

interface ResultPanelProps {
  result: AnalysisResponse | null;
}

interface MedicationItem {
  name?: string | null;
  dose?: string | null;
  frequency?: string | null;
  route?: string | null;
  duration?: string | null;
  notes?: string | null;
}

function renderValue(value: unknown): string {
  if (value === null || value === undefined || value === "") {
    return "No identificado";
  }
  if (Array.isArray(value)) {
    return value.length ? JSON.stringify(value, null, 2) : "[]";
  }
  if (typeof value === "object") {
    return JSON.stringify(value, null, 2);
  }
  return String(value);
}

export function ResultPanel({ result }: ResultPanelProps) {
  if (!result) {
    return (
      <section className="panel empty-state">
        <p className="eyebrow">Resultado</p>
        <h2>Listo para analizar</h2>
        <p>
          Sube una receta, orden médica o constancia simple para ver el resumen,
          la estructura validada y la trazabilidad de herramientas.
        </p>
      </section>
    );
  }

  const statusLabel =
    result.status === "success"
      ? "Exitoso"
      : result.status === "needs_review"
        ? "Requiere revisión"
        : "Error controlado";

  const extractedData = result.extracted_data as Record<string, unknown>;
  const medications = Array.isArray(extractedData.medications)
    ? (extractedData.medications as MedicationItem[])
    : [];
  const isRejectedDocument =
    result.summary.toLowerCase().includes("no es una receta u orden medica valida") ||
    result.warnings.some((warning) =>
      warning.toLowerCase().includes("no es una receta u orden medica valida"),
    );

  const metrics = [
    { label: "Estado", value: statusLabel },
    { label: "Documento", value: String(extractedData.document_classification ?? result.document_type) },
    { label: "Paciente", value: String(extractedData.patient_name ?? "No identificado") },
    { label: "Fecha", value: String(extractedData.document_date ?? "Sin fecha") },
    { label: "Medicamentos", value: String(medications.filter((item) => item?.name).length) },
    { label: "Warnings", value: String(result.warnings.length) },
  ];

  return (
    <section className="panel result-panel">
      <div className="result-hero">
        <div>
          <p className="eyebrow">Resultado estructurado</p>
          <h2>{statusLabel}</h2>
          <p>{result.summary}</p>
        </div>
        <div className={`status-badge status-${result.status}`}>
          {result.document_type}
        </div>
      </div>

      {isRejectedDocument ? (
        <article className="validation-banner">
          <p className="eyebrow">Validación</p>
          <h3>El archivo cargado no corresponde a una receta u orden médica.</h3>
          <p>El sistema sí pudo leerlo, pero no pudo validarlo porque no pertenece al tipo documental esperado.</p>
        </article>
      ) : null}

      <div className="metric-grid">
        {metrics.map((metric) => (
          <article key={metric.label} className="metric-card">
            <span>{metric.label}</span>
            <strong>{metric.value}</strong>
          </article>
        ))}
      </div>

      {medications.length ? (
        <article className="info-card medication-board">
          <h3>Medicamentos detectados</h3>
          <div className="medication-grid">
            {medications.map((medication, index) => (
              <div key={`${medication.name ?? "med"}-${index}`} className="medication-card">
                <strong>{medication.name ?? "Medicamento sin nombre"}</strong>
                <span>Dosis: {medication.dose ?? "No identificada"}</span>
                <span>Frecuencia: {medication.frequency ?? "No identificada"}</span>
                <span>Vía: {medication.route ?? "No identificada"}</span>
                <span>Duración: {medication.duration ?? "No identificada"}</span>
              </div>
            ))}
          </div>
        </article>
      ) : null}

      <div className="data-grid">
        {Object.entries(result.extracted_data).map(([key, value]) => (
          <article key={key} className="data-card">
            <p>{key}</p>
            <pre>{renderValue(value)}</pre>
          </article>
        ))}
      </div>

      <div className="result-columns">
        <article className="info-card">
          <h3>Advertencias</h3>
          {result.warnings.length ? (
            <ul>
              {result.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          ) : (
            <p>Sin advertencias.</p>
          )}
        </article>

        <article className="info-card">
          <h3>Preguntas de aclaración</h3>
          {result.clarifying_questions.length ? (
            <ul>
              {result.clarifying_questions.map((question) => (
                <li key={question}>{question}</li>
              ))}
            </ul>
          ) : (
            <p>No hacen falta aclaraciones adicionales.</p>
          )}
        </article>
      </div>

      <article className="info-card">
        <h3>Tool trace</h3>
        <div className="trace-list">
          {result.tool_trace.map((tool, index) => (
            <div key={`${tool.tool}-${index}`} className="trace-item">
              <strong>{tool.tool}</strong>
              <span>{tool.reason}</span>
              <span className={tool.success ? "trace-ok" : "trace-fail"}>
                {tool.success ? "success" : "error"}
              </span>
            </div>
          ))}
        </div>
      </article>
    </section>
  );
}
