import React from "react";
import { createRoot } from "react-dom/client";
import SeventhSenseDashboard from "../app/SeventhSenseDashboard";
import "../app/globals.css";

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <SeventhSenseDashboard />
  </React.StrictMode>,
);
