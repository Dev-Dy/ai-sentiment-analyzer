export type Sentiment = "positive" | "neutral" | "negative";

export type Highlight = {
  sentence: string;
  emoji: string;
  reason: string;
};

export type AnalyzeResult = {
  summary_lines: string[];
  sentiment: Sentiment;
  sentiment_explanation: string;
  highlights: Highlight[];
};

export type AnalyzeResponse = {
  cache_hit: boolean;
  cached_at: string | null;
  result: AnalyzeResult;
  raw_provider: string;
  model: string;
  latency_ms: number;
};

