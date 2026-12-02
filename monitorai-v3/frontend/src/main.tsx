import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { HashRouter } from "react-router-dom";
import { IdentityGate } from "./IdentityGate";
import "./styles.css";

const root = document.getElementById("root");
if (!root) throw new Error("Missing application root");

createRoot(root).render(
  <StrictMode>
    <HashRouter>
      <IdentityGate />
    </HashRouter>
  </StrictMode>,
);
