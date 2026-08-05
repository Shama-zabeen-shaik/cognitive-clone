import { useCallback, useEffect, useRef, useState } from "react";
import { datasetsService } from "../services/datasets";
import { modelsService, type FeatureImportance } from "../services/models";
import { trainingService } from "../services/training";
import type { ModelMetadata, TrainingRunSummary } from "../types/api";

const TARGETS = ["overload_binary", "fatigue_binary", "focus_decline_binary"];
const ALGORITHMS = ["logistic_regression", "random_forest", "xgboost"];
const SPLIT_STRATEGIES = ["group_by_participant", "group_by_session", "chronological_session"];

export function MlTraining() {
  const [datasetPath, setDatasetPath] = useState("");
  const [adapter, setAdapter] = useState("generic_canonical_csv");
  const [adapters, setAdapters] = useState<string[]>([]);
  const [targets, setTargets] = useState<string[]>(TARGETS);
  const [algorithms, setAlgorithms] = useState<string[]>(ALGORITHMS);
  const [splitStrategy, setSplitStrategy] = useState(SPLIT_STRATEGIES[0]);
  const [validation, setValidation] = useState<{ human_summary: string } | null>(null);
  const [run, setRun] = useState<TrainingRunSummary | null>(null);
  const [models, setModels] = useState<ModelMetadata[]>([]);
  const [selectedModel, setSelectedModel] = useState<ModelMetadata | null>(null);
  const [importance, setImportance] = useState<FeatureImportance | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    datasetsService.available().then((r) => {
      setAdapters(r.adapters);
      setDatasetPath(r.sample_dataset_path);
    });
    modelsService.list().then(setModels);
  }, []);

  const toggle = (list: string[], setList: (v: string[]) => void, value: string) => {
    setList(list.includes(value) ? list.filter((v) => v !== value) : [...list, value]);
  };

  const validate = async () => {
    const result = await datasetsService.validate(datasetPath, adapter);
    setValidation(result as { human_summary: string });
  };

  const pollRun = useCallback((runId: string) => {
    if (pollRef.current) clearInterval(pollRef.current);
    pollRef.current = setInterval(async () => {
      const r = await trainingService.get(runId);
      setRun(r);
      if (r.status === "completed" || r.status === "failed") {
        if (pollRef.current) clearInterval(pollRef.current);
        modelsService.list().then(setModels);
      }
    }, 1500);
  }, []);

  const startTraining = async () => {
    const r = await trainingService.start({
      dataset_path: datasetPath,
      adapter,
      targets,
      algorithms,
      split_strategy: splitStrategy,
    });
    setRun(r);
    pollRun(r.run_id);
  };

  const selectModel = async (m: ModelMetadata) => {
    setSelectedModel(m);
    setImportance(await modelsService.importance(m.model_id));
  };

  const activate = async (modelId: string) => {
    await modelsService.activate(modelId);
    modelsService.list().then(setModels);
  };

  return (
    <div className="page">
      <div className="page-header">
        <h1>ML Training</h1>
      </div>

      <div className="panel">
        <div className="panel-title">Configuration</div>
        <div className="form-grid">
          <label>
            Dataset path
            <input value={datasetPath} onChange={(e) => setDatasetPath(e.target.value)} />
          </label>
          <label>
            Adapter
            <select value={adapter} onChange={(e) => setAdapter(e.target.value)}>
              {adapters.map((a) => (
                <option key={a} value={a}>
                  {a}
                </option>
              ))}
            </select>
          </label>
          <label>
            Split strategy
            <select value={splitStrategy} onChange={(e) => setSplitStrategy(e.target.value)}>
              {SPLIT_STRATEGIES.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="checkbox-row">
          <span className="checkbox-row-label">Targets</span>
          {TARGETS.map((t) => (
            <label key={t} className="checkbox">
              <input type="checkbox" checked={targets.includes(t)} onChange={() => toggle(targets, setTargets, t)} />
              {t}
            </label>
          ))}
        </div>
        <div className="checkbox-row">
          <span className="checkbox-row-label">Algorithms</span>
          {ALGORITHMS.map((a) => (
            <label key={a} className="checkbox">
              <input type="checkbox" checked={algorithms.includes(a)} onChange={() => toggle(algorithms, setAlgorithms, a)} />
              {a}
            </label>
          ))}
        </div>

        <div className="button-row">
          <button onClick={validate}>Validate dataset</button>
          <button onClick={startTraining} disabled={run?.status === "running" || run?.status === "pending"}>
            Start training
          </button>
        </div>

        {validation && (
          <pre className="log-block">{validation.human_summary}</pre>
        )}
      </div>

      {run && (
        <div className="panel">
          <div className="panel-title">
            Training run {run.run_id} — <span className={`status-pill status-${run.status}`}>{run.status}</span>
          </div>
          {run.error_message && <div className="alert alert-error">{run.error_message}</div>}
          <pre className="log-block">{run.log_lines.join("\n")}</pre>
        </div>
      )}

      <div className="panel">
        <div className="panel-title">Model comparison</div>
        <table className="data-table">
          <thead>
            <tr>
              <th>Model</th>
              <th>Target</th>
              <th>Algorithm</th>
              <th>Precision</th>
              <th>Recall</th>
              <th>F1</th>
              <th>PR-AUC</th>
              <th>ROC-AUC</th>
              <th>Active</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {models.map((m) => (
              <tr key={m.model_id} className={selectedModel?.model_id === m.model_id ? "row-selected" : ""} onClick={() => selectModel(m)}>
                <td>{m.model_id}</td>
                <td>{m.target}</td>
                <td>{m.algorithm}</td>
                <td>{m.evaluation_metrics.precision?.toFixed(3) ?? "—"}</td>
                <td>{m.evaluation_metrics.recall?.toFixed(3) ?? "—"}</td>
                <td>{m.evaluation_metrics.f1?.toFixed(3) ?? "—"}</td>
                <td>{m.evaluation_metrics.pr_auc?.toFixed(3) ?? "—"}</td>
                <td>{m.evaluation_metrics.roc_auc?.toFixed(3) ?? "—"}</td>
                <td>{m.active ? "✔" : ""}</td>
                <td>
                  {!m.active && (
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        activate(m.model_id);
                      }}
                    >
                      Activate
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {selectedModel && (
        <div className="panel-grid">
          <div className="panel">
            <div className="panel-title">Confusion matrix — {selectedModel.model_id}</div>
            {selectedModel.evaluation_metrics.confusion_matrix ? (
              <table className="confusion-table">
                <tbody>
                  {selectedModel.evaluation_metrics.confusion_matrix.map((row, i) => (
                    <tr key={i}>
                      {row.map((cell, j) => (
                        <td key={j}>{cell}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="hint">Not available.</p>
            )}
            <div className="kv"><span>Calibration method</span><strong>{selectedModel.calibration_method ?? "n/a"}</strong></div>
            <div className="kv"><span>Feature count</span><strong>{selectedModel.feature_list.length}</strong></div>
            <div className="kv"><span>Dataset fingerprint</span><strong>{selectedModel.dataset_fingerprint}</strong></div>
          </div>

          <div className="panel">
            <div className="panel-title">Feature importance ({importance?.method})</div>
            {importance && (
              <ul className="importance-list">
                {Object.entries(importance.global_importance)
                  .sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
                  .slice(0, 12)
                  .map(([feature, value]) => (
                    <li key={feature}>
                      <span>{feature}</span>
                      <div className="importance-bar-track">
                        <div
                          className={`importance-bar ${value < 0 ? "importance-bar-neg" : ""}`}
                          style={{ width: `${Math.min(100, Math.abs(value) * 100)}%` }}
                        />
                      </div>
                    </li>
                  ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
