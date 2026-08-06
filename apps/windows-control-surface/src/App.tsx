import { HashRouter, Route, Routes } from "react-router-dom";
import { Nav } from "./components/Nav";
import { InterventionOutcomes } from "./pages/InterventionOutcomes";
import { LiveState } from "./pages/LiveState";
import { MlTraining } from "./pages/MlTraining";
import { ModelRegistry } from "./pages/ModelRegistry";
import { PhoneDevice } from "./pages/PhoneDevice";
import { PrivacyLimitations } from "./pages/PrivacyLimitations";
import { Rb3Device } from "./pages/Rb3Device";
import { SignalExplorer } from "./pages/SignalExplorer";
import { SystemStatus } from "./pages/SystemStatus";
import { WatchDevice } from "./pages/WatchDevice";

export function App() {
  return (
    <HashRouter>
      <div className="app-shell">
        <Nav />
        <main className="app-main">
          <Routes>
            <Route path="/" element={<LiveState />} />
            <Route path="/signals" element={<SignalExplorer />} />
            <Route path="/training" element={<MlTraining />} />
            <Route path="/registry" element={<ModelRegistry />} />
            <Route path="/interventions" element={<InterventionOutcomes />} />
            <Route path="/system" element={<SystemStatus />} />
            <Route path="/phone" element={<PhoneDevice />} />
            <Route path="/watch" element={<WatchDevice />} />
            <Route path="/rb3" element={<Rb3Device />} />
            <Route path="/privacy" element={<PrivacyLimitations />} />
          </Routes>
        </main>
      </div>
    </HashRouter>
  );
}
