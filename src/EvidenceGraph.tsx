import { useEffect, useRef, useState } from "react";
import type { Core, ElementDefinition } from "cytoscape";
type Props = {
  question: string;
  evidence: { title: string; quote: string; id: number }[];
  claims: { id: number; claim: string }[];
  theme: string;
};
export function EvidenceGraph({ question, evidence, claims, theme }: Props) {
  const node = useRef<HTMLDivElement>(null),
    [detail, show] = useState(question);
  useEffect(() => {
    let active = true,
      graph: Core | undefined;
    async function draw() {
      const { default: cytoscape } = await import("cytoscape");
      if (!node.current || !active) return;
      const elements: ElementDefinition[] = [
        { data: { id: "inquiry", label: "Inquiry", detail: question } },
      ];
      for (const e of evidence) {
        elements.push(
          {
            data: {
              id: "s" + e.id,
              label: "S" + e.id,
              detail: e.title + " — " + e.quote,
            },
          },
          { data: { source: "inquiry", target: "s" + e.id } },
        );
      }
      claims.forEach((c, i) =>
        elements.push(
          { data: { id: "c" + i, label: "Claim " + (i + 1), detail: c.claim } },
          { data: { source: "s" + c.id, target: "c" + i } },
        ),
      );
      graph = cytoscape({
        container: node.current,
        elements,
        layout: { name: "breadthfirst", directed: true, padding: 20 },
        style: [
          {
            selector: "node",
            style: {
              label: "data(label)",
              "background-color": "#76bb9d",
              color: theme === "dark" ? "#eff6f1" : "#152e24",
              "font-size": 12,
              "text-margin-y": -4,
            },
          },
          {
            selector: "edge",
            style: {
              width: 2,
              "line-color": "#668f7d",
              "target-arrow-color": "#668f7d",
              "target-arrow-shape": "triangle",
              "curve-style": "bezier",
            },
          },
        ],
        minZoom: 0.15,
        maxZoom: 4,
      });
      graph.on("tap", "node", (e) => show(e.target.data("detail")));
    }
    draw().catch((e) => {
      if (active) show(String(e));
    });
    return () => {
      active = false;
      graph?.destroy();
    };
  }, [question, evidence, claims, theme]);
  return (
    <section className="panel labresult graphpanel">
      <h2>Evidence graph</h2>
      <p className="muted">Select a node to inspect its source or claim.</p>
      <div ref={node} style={{ height: 300 }} />
      <p aria-live="polite">{detail}</p>
    </section>
  );
}
