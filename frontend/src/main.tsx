import "@fontsource-variable/figtree";
import "@fontsource-variable/figtree/wght-italic.css";
import "@fontsource-variable/jetbrains-mono";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { applyTheme, readThemeChoice } from "./lib/theme";
import "./styles/tokens.css";
import "./styles/base.css";
import "./styles/pages.css";
import "./styles/studio.css";
import "./styles/adaptation.css";
import "./styles/project-pages.css";
import "./styles/analysis.css";
import "./styles/workspace.css";
import "./styles/laboratory.css";
import "./styles/influencer.css";
import "./styles/publication.css";
import "./styles/inbox.css";
import "./styles/candidates.css";
import "./styles/go-to.css";
import "./styles/flow.css";
import "./styles/now-actions.css";
import "./styles/voices.css";

// Aplica o tema antes do primeiro desenho, para não piscar o tema errado.
applyTheme(readThemeChoice());

const root = document.getElementById("root");
if (!root) throw new Error("elemento #root ausente");
createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
