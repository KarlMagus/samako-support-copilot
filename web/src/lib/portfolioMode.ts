export function isPortfolioMode(): boolean {
  if (typeof window === "undefined") return false;
  return new URLSearchParams(window.location.search).get("mode") === "portfolio";
}

export function neutralizeSamako(text: string, portfolio: boolean): string {
  if (!portfolio) return text;
  return text
    .replace(/Samako's/gi, "an international DTC brand's")
    .replace(/Samako Support Copilot/gi, "Cross-Lingual (NL/DE/EN) Customer Support Copilot")
    .replace(/\bSamako\b/gi, "the brand");
}
