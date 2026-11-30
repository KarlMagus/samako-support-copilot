import { checkNumberAndOrderParity, type OperatorLang } from "./engine";
import { resolveGatewayUrl } from "./gatewayConfig";

export interface LiveCitation {
  chunk_id: string;
  quote: string;
}

export interface LiveDraftResult {
  provenance: "live_gemini" | "edge_cache" | "offline_fallback";
  model: string;
  latencyMs: number;
  language: string;
  category: string;
  confidence: number;
  summaryEn: string;
  unanswerable: boolean;
  reply: string;
  glossOperator: string;
  citations: LiveCitation[];
  citationsGrounded: boolean;
  glossParityOk: boolean;
  fallbackReason?: string;
}

const KB_CHUNKS: Record<string, string> = {
  kb_shipping_delivery:
    "Orders placed on business days before 16:00 CET are dispatched the same day. Standard delivery takes 1 to 2 business days in the Netherlands and 2 to 4 business days in Germany via PostNL or DHL.",
  kb_shipping_fees:
    "Shipping is free for orders of EUR 35.00 or more. Orders below EUR 35.00 carry a shipping fee of EUR 3.95 in the Netherlands and EUR 4.95 in Germany.",
  kb_shipping_tracking:
    "A tracking link is sent by email as soon as your order leaves the warehouse. Delivery addresses can only be updated within 1 hour of placing an order before packing starts. If tracking shows no movement for more than 3 business days, share your order number so an agent can open a carrier investigation.",
  kb_returns_window:
    "Customers can return unopened and unused cleaning products within 30 days of delivery. For voluntary returns, a flat return label fee of EUR 4.95 is deducted from the refund amount.",
  kb_returns_damaged:
    "If a bottle arrived leaking or the wrong item was shipped, report it within 7 days of delivery with a clear photo and your order number. A support specialist will arrange a free replacement or full refund.",
  kb_returns_refund:
    "Once the returned parcel is checked in at our warehouse, refunds are issued within 5 business days back to the original payment method.",
  kb_care_pods:
    "Dissolve 1 concentrated cleaning pod in 500 ml of lukewarm water inside the reusable spray bottle. Gently shake for 15 seconds until the water-soluble film dissolves completely.",
  kb_care_surfaces:
    "The all-purpose and bathroom cleaners are safe for glazed tile, glass, stainless steel, and acrylic. Never use acidic descalers on unsealed natural stone, marble, limestone, or waxed wood, as etching may occur.",
  kb_care_microfiber:
    "Machine wash microfiber cloths at a maximum of 40 degrees Celsius without fabric softener or bleach. Air dry the cloths to preserve fiber performance.",
  kb_care_storage:
    "Store bottles and pods upright in a dry place between 5 and 25 degrees Celsius, out of reach of children and pets.",
};

function verifyCitations(citations: LiveCitation[]): boolean {
  if (!citations.length) return false;
  return citations.every((c) => {
    const chunk = KB_CHUNKS[c.chunk_id];
    if (!chunk) return false;
    return chunk.replace(/\s+/g, " ").toLowerCase().includes(c.quote.replace(/\s+/g, " ").trim().toLowerCase());
  });
}

export async function generateLiveGroundedDraft(
  redactedSubject: string,
  redactedBody: string,
  operatorLang: OperatorLang
): Promise<LiveDraftResult> {
  const gatewayUrl = resolveGatewayUrl();
  if (!gatewayUrl) {
    return {
      provenance: "offline_fallback",
      model: "deterministic-rules (gateway unconfigured)",
      latencyMs: 0,
      language: operatorLang,
      category: "other",
      confidence: 0,
      summaryEn: "Gateway URL is not configured yet; deterministic safety & PII gates ran locally.",
      unanswerable: true,
      reply: "",
      glossOperator: "",
      citations: [],
      citationsGrounded: false,
      glossParityOk: true,
      fallbackReason: "Gateway URL not configured yet.",
    };
  }

  try {
    const resp = await fetch(`${gatewayUrl}/v1/extract`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        project_id: "samako-support-copilot",
        context: { operator_lang: operatorLang },
        redacted_text: `${redactedSubject}\n\n${redactedBody}`.slice(0, 3000),
      }),
    });

    if (!resp.ok) {
      throw new Error(`Gateway HTTP ${resp.status}`);
    }

    const json = (await resp.json()) as {
      ok: boolean;
      provenance: "live_gemini" | "edge_cache";
      model: string;
      latency_ms: number;
      data: {
        language: string;
        category: string;
        confidence: number;
        summary_en: string;
        unanswerable: boolean;
        reply: string;
        gloss_operator: string;
        citations: LiveCitation[];
      };
    };
    if (!json.ok || !json.data) throw new Error("Invalid gateway payload");

    const citations = json.data.citations || [];
    const grounded = json.data.unanswerable ? false : verifyCitations(citations);
    const parity = checkNumberAndOrderParity(json.data.reply || "", json.data.gloss_operator || "");

    return {
      provenance: json.provenance,
      model: json.model,
      latencyMs: json.latency_ms,
      language: json.data.language,
      category: json.data.category,
      confidence: json.data.confidence,
      summaryEn: json.data.summary_en,
      unanswerable: json.data.unanswerable || !grounded,
      reply: json.data.reply,
      glossOperator: json.data.gloss_operator,
      citations,
      citationsGrounded: grounded,
      glossParityOk: parity.numbersMatch,
    };
  } catch (err) {
    return {
      provenance: "offline_fallback",
      model: "deterministic-rules (quota/network fallback)",
      latencyMs: 0,
      language: operatorLang,
      category: "other",
      confidence: 0,
      summaryEn: "Live AI proxy unavailable or rate-limited; deterministic guardrails remain active.",
      unanswerable: true,
      reply: "",
      glossOperator: "",
      citations: [],
      citationsGrounded: false,
      glossParityOk: true,
      fallbackReason: err instanceof Error ? err.message : "Network error",
    };
  }
}
