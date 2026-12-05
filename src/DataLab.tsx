import {apiURL} from "./workspace";
import { useEffect, useRef, useState } from "react";
type Result = {
  rows: number;
  columns: {
    name: string;
    count: number;
    missing: number;
    mean: number;
    median: number;
    sd: number | null;
  }[];
  series: Record<string, (number | null)[]>;
  row_numbers: number[];
  association: null | {
    x: string;
    y: string;
    slope: number;
    spearman: number;
    n: number;
  };
};
export function DataLab({ theme }: { theme: string }) {
  const [text, edit] = useState(""),
    [result, show] = useState<Result | null>(null),
    [key, select] = useState(""),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  const chart = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!result || !chart.current) return;
    const node = chart.current;
    let alive = true,
      cleanup = () => {};
    import("plotly.js-basic-dist-min")
      .then(async (plot) => {
        if (!alive) return;
        const fg = getComputedStyle(node).color;
        await plot.react(
          node,
          [
            {
              x: result.row_numbers,
              y: result.series[key],
              type: "scatter",
              mode: "markers",
              marker: { color: theme === "dark" ? "#99edc6" : "#206846" },
              name: key,
            },
          ],
          {
            autosize: true,
            height: 320,
            paper_bgcolor: "transparent",
            plot_bgcolor: "transparent",
            font: { color: fg },
            margin: { l: 55, r: 15, t: 10, b: 50 },
            xaxis: { title: { text: "CSV row" } },
            yaxis: { automargin: true },
          },
          {
            responsive: true,
            displaylogo: false,
            modeBarButtonsToRemove: ["sendChartToCloud"],
          },
        );
        cleanup = () => plot.purge(node);
        if (!alive) cleanup();
      })
      .catch((e) => {
        if (alive) fail(String(e));
      });
    return () => {
      alive = false;
      cleanup();
    };
  }, [result, key, theme]);
  async function analyze() {
    wait(true);
    fail("");
    show(null);
    try {
      const r = await fetch(apiURL("/api/analyze"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      const data = await r.json();
      if (!r.ok)
        throw Error(
          typeof data.detail === "string"
            ? data.detail
            : "CSV exceeds input limits.",
        );
      select(data.columns[0].name);
      show(data);
    } catch (e) {
      fail(String(e));
    } finally {
      wait(false);
    }
  }
  return (
    <>
      <h1>Data lab</h1>
      <div className="panel">
        <label htmlFor="csv">CSV with a header row</label>
        <textarea
          id="csv"
          rows={5}
          value={text}
          maxLength={250000}
          onChange={(e) => {
            edit(e.target.value);
            show(null);
          }}
        />
        <div className="actions">
          <label className="upload">
            Attach CSV
            <input
              type="file"
              accept=".csv"
              onChange={async (e) => {
                const f = e.target.files?.[0];
                if (!f) return;
                try {
                  if (f.size > 250000)
                    throw Error("Choose a CSV up to 250 KB.");
                  edit(await f.text());
                  show(null);
                  fail("");
                } catch (e) {
                  fail(String(e));
                }
              }}
            />
          </label>
          <button
            className="primary"
            disabled={!text.trim() || busy}
            onClick={analyze}
          >
            {busy ? "Analyzing…" : "Analyze CSV"}
          </button>
        </div>
        {error && (
          <p role="alert" className="alert">
            {error}
          </p>
        )}
      </div>
      {result && (
        <section className="panel labresult">
          <header>
            <h2>Numeric summary</h2>
            <small>{result.rows} rows</small>
          </header>
          <div className="tablewrap">
            <table>
              <thead>
                <tr>
                  {[
                    "Column",
                    "Count",
                    "Missing",
                    "Mean",
                    "Median",
                    "Sample SD",
                  ].map((c) => (
                    <th key={c}>{c}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {result.columns.map((c) => (
                  <tr key={c.name}>
                    <td>{c.name}</td>
                    {[c.count, c.missing, c.mean, c.median, c.sd].map(
                      (v, i) => (
                        <td key={i}>{v?.toLocaleString() ?? "—"}</td>
                      ),
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {result.association && (
            <p>
              For {result.association.n} paired observations of{" "}
              {result.association.x} and {result.association.y}, the fitted
              slope is {result.association.slope.toPrecision(4)} and Spearman’s
              ρ is {result.association.spearman.toFixed(3)}.
            </p>
          )}
          <label>
            Plot column
            <select
              aria-label="Plot column"
              value={key}
              onChange={(e) => select(e.target.value)}
            >
              {result.columns.map((c) => (
                <option key={c.name}>{c.name}</option>
              ))}
            </select>
          </label>
          <div ref={chart} />
          <small>
            Showing {result.row_numbers.length} evenly spaced rows. Statistics
            use the full table.
          </small>
        </section>
      )}
    </>
  );
}
