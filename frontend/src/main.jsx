import "./global.css";
import React from "react";
import { createRoot } from "react-dom/client";
import GraphismeSection from "./GraphismeSection.jsx";

const root = document.getElementById("graphisme-root");
if (root) {
  createRoot(root).render(
    <React.StrictMode>
      <GraphismeSection />
    </React.StrictMode>
  );
}
