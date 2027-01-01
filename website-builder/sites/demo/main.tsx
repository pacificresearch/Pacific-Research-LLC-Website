import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { SiteRenderer, collectOverrides } from "@wsb/blocks";
import "./styles.css";
import "@wsb/blocks/styles.css";
import pageTree from "./pageTree.json";
import { artDirection } from "./artDirection";

// Local overrides win: sites/<name>/overrides/<SectionComponent>.tsx
const overrides = collectOverrides(import.meta.glob("./overrides/*.tsx", { eager: true }));

const root = document.getElementById("root");
if (!root) throw new Error("#root missing from index.html");

createRoot(root).render(
  <StrictMode>
    <SiteRenderer spec={pageTree} art={artDirection} overrides={overrides} />
  </StrictMode>,
);
