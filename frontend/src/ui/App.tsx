import React, { useMemo, useRef, useState } from "react";
import { analyzeText } from "./api";
import type { AnalyzeResponse, Sentiment } from "./types";

function sentimentColor(s: Sentiment): string {
  if (s === "positive") return "rgba(34,197,94,0.95)";
  if (s === "negative") return "rgba(239,68,68,0.95)";
  return "rgba(59,130,246,0.95)";
}

export function App() {
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<AnalyzeResponse | null>(null);

  const abortRef = useRef<AbortController | null>(null);
  const inputCount = useMemo(() => text.length, [text]);

  async function onAnalyze() {
    setError(null);
    setData(null);

    abortRef.current?.abort();
    const ac = new AbortController();
    abortRef.current = ac;

    setLoading(true);
    try {
      const res = await analyzeText(text, ac.signal);
      setData(res);
    } catch (e) {
      if ((e as any)?.name === "AbortError") return;
      setError((e as Error).message || "Unknown error");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ maxWidth: 1100, margin: "0 auto", padding: "32px 16px 60px" }}>
      <header style={{ display: "flex", gap: 16, alignItems: "baseline", marginBottom: 14 }}>
        <h1 style={{ margin: 0, fontSize: 28, letterSpacing: 0.2 }}>AI Summary + Sentiment</h1>
        <div style={{ color: "rgba(255,255,255,0.65)", fontSize: 13 }}>
          Paste text → get 4-line summary, sentiment, and emoji evidence.
        </div>
      </header>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "1fr",
          gap: 14,
          background: "rgba(255,255,255,0.06)",
          border: "1px solid rgba(255,255,255,0.12)",
          borderRadius: 16,
          padding: 16,
          boxShadow: "0 18px 45px rgba(0,0,0,0.35)",
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", gap: 12 }}>
          <div style={{ fontWeight: 600 }}>Input</div>
          <div style={{ color: "rgba(255,255,255,0.65)", fontSize: 12 }}>{inputCount} chars</div>
        </div>

        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Paste up to ~2 pages of content here…"
          style={{
            width: "100%",
            minHeight: 220,
            resize: "vertical",
            padding: 14,
            borderRadius: 12,
            border: "1px solid rgba(255,255,255,0.12)",
            background: "rgba(0,0,0,0.25)",
            color: "rgba(255,255,255,0.92)",
            outline: "none",
            lineHeight: 1.45,
          }}
        />

        <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
          <button
            onClick={onAnalyze}
            disabled={loading || text.trim().length === 0}
            style={{
              padding: "10px 14px",
              borderRadius: 12,
              border: "1px solid rgba(255,255,255,0.14)",
              background: loading ? "rgba(124,58,237,0.55)" : "rgba(124,58,237,0.9)",
              color: "white",
              cursor: loading ? "not-allowed" : "pointer",
              fontWeight: 700,
            }}
          >
            {loading ? "Analyzing…" : "Analyze"}
          </button>
          <button
            onClick={() => {
              abortRef.current?.abort();
              setLoading(false);
            }}
            disabled={!loading}
            style={{
              padding: "10px 14px",
              borderRadius: 12,
              border: "1px solid rgba(255,255,255,0.14)",
              background: "rgba(255,255,255,0.06)",
              color: "rgba(255,255,255,0.9)",
              cursor: loading ? "pointer" : "not-allowed",
              fontWeight: 600,
            }}
          >
            Cancel
          </button>
          {error ? <div style={{ color: "rgba(239,68,68,0.95)" }}>{error}</div> : null}
        </div>
      </div>

      {data ? (
        <div style={{ marginTop: 18, display: "grid", gap: 14 }}>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "1fr 1fr",
              gap: 14,
            }}
          >
            <section
              style={{
                background: "rgba(255,255,255,0.06)",
                border: "1px solid rgba(255,255,255,0.12)",
                borderRadius: 16,
                padding: 16,
              }}
            >
              <div style={{ fontWeight: 700, marginBottom: 10 }}>4-line summary</div>
              <div style={{ lineHeight: 1.55 }}>
                {data.result.summary_lines.map((line, i) => (
                  <div key={i} style={{ marginBottom: 6 }}>
                    {line}
                  </div>
                ))}
              </div>
            </section>

            <section
              style={{
                background: "rgba(255,255,255,0.06)",
                border: "1px solid rgba(255,255,255,0.12)",
                borderRadius: 16,
                padding: 16,
              }}
            >
              <div style={{ fontWeight: 700, marginBottom: 10 }}>Sentiment</div>
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <div
                  style={{
                    padding: "6px 10px",
                    borderRadius: 999,
                    background: "rgba(255,255,255,0.06)",
                    border: `1px solid ${sentimentColor(data.result.sentiment)}`,
                    color: sentimentColor(data.result.sentiment),
                    fontWeight: 800,
                    textTransform: "uppercase",
                    letterSpacing: 0.6,
                    fontSize: 12,
                  }}
                >
                  {data.result.sentiment}
                </div>
                <div style={{ color: "rgba(255,255,255,0.72)" }}>
                  {data.result.sentiment_explanation}
                </div>
              </div>

              <div style={{ marginTop: 10, color: "rgba(255,255,255,0.65)", fontSize: 12 }}>
                {data.cache_hit ? "Cache hit" : "Fresh"} • model {data.model} •{" "}
                {data.latency_ms ? `${data.latency_ms}ms` : "—"}
              </div>
            </section>
          </div>

          <section
            style={{
              background: "rgba(255,255,255,0.06)",
              border: "1px solid rgba(255,255,255,0.12)",
              borderRadius: 16,
              padding: 16,
            }}
          >
            <div style={{ fontWeight: 700, marginBottom: 10 }}>Evidence highlights</div>
            <div style={{ display: "grid", gap: 10 }}>
              {data.result.highlights.map((h, idx) => (
                <div
                  key={idx}
                  style={{
                    background: "rgba(255,255,255,0.05)",
                    border: "1px solid rgba(255,255,255,0.10)",
                    borderRadius: 14,
                    padding: 12,
                  }}
                >
                  <div style={{ display: "flex", gap: 10, alignItems: "baseline" }}>
                    <div style={{ fontSize: 18 }}>{h.emoji}</div>
                    <div style={{ fontWeight: 700, color: "rgba(255,255,255,0.92)" }}>
                      {h.reason}
                    </div>
                  </div>
                  <div style={{ marginTop: 6, lineHeight: 1.5, color: "rgba(255,255,255,0.86)" }}>
                    “{h.sentence}”
                  </div>
                </div>
              ))}
            </div>
          </section>
        </div>
      ) : null}

      <footer style={{ marginTop: 20, color: "rgba(255,255,255,0.55)", fontSize: 12 }}>
        Tip: For best results, include context and outcomes. The backend caches identical inputs to
        reduce cost.
      </footer>
    </div>
  );
}

