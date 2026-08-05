import { useEffect, useState } from "react";
import { modelsService } from "../services/models";
import type { ModelMetadata } from "../types/api";

export function ModelRegistry() {
  const [models, setModels] = useState<ModelMetadata[]>([]);

  const load = () => modelsService.list().then(setModels);
  useEffect(() => {
    load();
  }, []);

  const activate = async (modelId: string) => {
    try {
      await modelsService.activate(modelId);
      load();
    } catch (e) {
      alert(String(e));
    }
  };

  return (
    <div className="page">
      <div className="page-header">
        <h1>Model Registry</h1>
      </div>
      <div className="panel">
        <table className="data-table">
          <thead>
            <tr>
              <th>Model ID</th>
              <th>Target</th>
              <th>Algorithm</th>
              <th>Schema</th>
              <th>Features</th>
              <th>Dataset fingerprint</th>
              <th>Created</th>
              <th>Active</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {models.map((m) => (
              <tr key={m.model_id}>
                <td>{m.model_id}</td>
                <td>{m.target}</td>
                <td>{m.algorithm}</td>
                <td>{m.schema_version}</td>
                <td>{m.feature_list.length}</td>
                <td title={m.dataset_fingerprint}>{m.dataset_fingerprint.slice(0, 10)}…</td>
                <td>{new Date(m.training_timestamp).toLocaleString()}</td>
                <td>{m.active ? "✔" : ""}</td>
                <td>
                  {!m.active && <button onClick={() => activate(m.model_id)}>Activate</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {models.length === 0 && <p className="hint">No models registered yet — run a training job on the ML Training page.</p>}
      </div>
    </div>
  );
}
