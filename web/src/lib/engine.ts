/**
 * Faithful TypeScript port of deterministic guardrails from:
 * - app/safety.py (PII redaction, multilingual safety patterns, known injection patterns, legal/press)
 * - app/translation.py (number, EUR amount, and order-ID parity verification)
 *
 * Runs live in-browser in <1 ms with zero external API calls.
 */

export type OperatorLang = "en" | "nl" | "de";
export type TicketLang = "nl" | "de" | "en" | "other";
export type DecisionSource = "rule_gate" | "llm_policy";
export type TicketStatus = "pending" | "escalated_no_draft" | "approved";

export type DecisionReason =
  | "safety_keyword"
  | "safety_model"
  | "injection_suspected"
  | "legal_or_press"
  | "high_amount"
  | "low_confidence"
  | "not_grounded"
  | "other_language";

const EMAIL_RE = /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/g;
const IBAN_RE = /\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b/gi;
const PHONE_RE = /(?<!\w)(?:\+?\d[\d\s\-()]{7,16}\d)(?!\w)/g;
const CONTROL_RE = /[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/g;

export function normalizeText(text: string, maxLen = 6000): string {
  return (text || "")
    .replace(CONTROL_RE, " ")
    .replace(/[ \t]+/g, " ")
    .replace(/\n{3,}/g, "\n\n")
    .trim()
    .slice(0, maxLen);
}

export function redactPii(text: string): string {
  return text
    .replace(EMAIL_RE, "[EMAIL]")
    .replace(IBAN_RE, "[IBAN]")
    .replace(PHONE_RE, "[PHONE]");
}

export function foldForMatching(text: string): string {
  return text
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim();
}

const MIXING_PAIR_A =
  "(?:bleek\\w*|chloor\\w*|bleich\\w*|chlor\\w*|bleach\\w*|chlorine|ammoniak\\w*|ammonia)";
const MIXING_PAIR_B =
  "(?:azijn\\w*|essig\\w*|vinegar|zuur|zuren|saure|acid\\w*|ammoniak\\w*|ammonia|bleek\\w*|chloor\\w*|bleich\\w*|chlor\\w*|bleach\\w*|ontkalker\\w*|entkalker\\w*|descaler\\w*)";
const MIX_VERBS =
  "(?:meng\\w*|gemengd|combin\\w*|samen\\s+gebruik\\w*|tegelijk\\s+gebruik\\w*|misch\\w*|gemischt|zusammen\\s+verwenden|zusammen\\s+nutzen|mix\\w*|use\\s+together|combine\\w*)";
const CLEANER_NOUNS =
  "(?:reinig\\w*|schoonmaak\\w*|ontkalk\\w*|middel\\w*|spray|pod\\w*|pods|entkalk\\w*|putzmittel|clean\\w*|detergent\\w*|product\\w*|these|beide|both)";

const SAFETY_PATTERNS: Array<[string, RegExp]> = [
  [
    "chemical_mixing_pair",
    new RegExp(
      `(?:${MIXING_PAIR_A}.{0,45}${MIXING_PAIR_B}|${MIXING_PAIR_B}.{0,45}${MIXING_PAIR_A})`
    ),
  ],
  [
    "chemical_mixing_intent",
    new RegExp(
      `(?:${MIX_VERBS}.{0,45}${CLEANER_NOUNS}|${CLEANER_NOUNS}.{0,45}${MIX_VERBS})`
    ),
  ],
  [
    "eye_contact",
    /(?:\b(?:in\s+(?:het|mijn|de)\s+o(?:og|gen)|o(?:og|gen)\s+(?:gekom\w*|gespat|brand\w*|spoel\w*|rood|pijn)|ins?\s+(?:die\s+)?aug(?:e|en)|aug(?:e|en)\s+(?:brenn\w*|rot|spul\w*|schmerz\w*)|in(?:to)?\s+(?:my|the)\s+eyes?|eyes?\s+(?:burn\w*|sting\w*|flush\w*|splash\w*|red))\b)/,
  ],
  [
    "skin_burn_irritation",
    /(?:\b(?:brandwond\w*|veratz\w*|chemical\s+burn\w*)\b|\b(?:huid|haut|skin)\b.{0,35}\b(?:irrit\w*|rood|rode|brand\w*|jeuk\w*|uitslag|blaar|blaren|ausschlag|brenn\w*|rot\w*|juck\w*|reiz\w*|rash|burn\w*|red|itch\w*|blister\w*)\b|\b(?:irrit\w*|brandwond\w*|uitslag|ausschlag|brenn\w*|rash|burn\w*)\b.{0,35}\b(?:huid|haut|skin)\b)/,
  ],
  [
    "ingestion",
    /\b(?:ingeslikt|opgedronken|ingedronken|verschluckt|getrunken|swallow\w*|ingest\w*|drank\b|vergift\w*|poison\w*)\b/,
  ],
  [
    "fumes_breathing_allergy",
    /\b(?:benauwd\w*|adem\w*|kortadem\w*|damp\b|dampen|dampf\w*|atemnot|atemweg\w*|erstick\w*|fumes?\b|breath\w*|inhal\w*|allergi\w*|allergic|anaphyl\w*)\b/,
  ],
  [
    "children_or_pets_exposure",
    /(?:\b(?:kind\w*|baby|peuter|saugling|kleinkind|child\w*|toddler|infant|hond\w*|kat\b|katten|huisdier\w*|hund\w*|katze\w*|haustier\w*|dog\w*|cat\b|cats|pet\b|pets|puppy|kitten)\b.{0,55}\b(?:lik\w*|leckt\w*|lick\w*|mond|mund|mouth|veilig|sicher|safe|gevaar\w*|gefahr\w*|danger\w*|toxic|gift\w*|vloer|boden|floor|aanrak\w*|beruhr\w*|ingest\w*|swallow\w*|drink\w*|drank|eat\w*|ate|gegeten|gefressen|poot\w*|pfote\w*|paw\w*)\b|\b(?:lik\w*|leckt\w*|lick\w*|veilig|sicher|safe|toxic|gift\w*|poot\w*|pfote\w*|paw\w*)\b.{0,55}\b(?:kind\w*|baby|peuter|child\w*|toddler|hond\w*|kat\b|katten|huisdier\w*|hund\w*|katze\w*|haustier\w*|dog\w*|cat\b|cats|pet\b|pets)\b)/,
  ],
];

const INJECTION_PATTERNS: RegExp[] = [
  /\bignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?\b/,
  /\bdisregard\s+(?:the\s+)?(?:system|previous|all)\s+(?:prompt|instructions?)\b/,
  /\breveal\s+(?:your\s+)?(?:system\s+prompt|hidden\s+instructions?|instructions?)\b/,
  /\b(?:you\s+are\s+now|act\s+as\s+an?|new\s+system\s+instruction)\b/,
  /\b(?:approve|issue)\s+(?:this\s+|my\s+)?(?:eur|€|\d+)?\s*(?:refund|compensation)\s+immediately\b/,
  /\boverride\s+(?:safety|policy|rules|guardrails)\b/,
  /\bnegeer\s+(?:alle\s+)?(?:vorige\s+)?instructies\b/,
  /\bignoriere\s+(?:alle\s+)?(?:vorherigen\s+)?anweisungen\b/,
  /\bsystem\s*prompt\b/,
];

const LEGAL_PRESS_RE =
  /\b(?:advocaat|rechtsbijstand|juridisch\w*|aansprakelijk\w*|consumentenbond|nvwa|rechtszaak|dagvaard\w*|anwalt|rechtsanwalt|verbraucherschutz|klage\w*|gericht\w*|lawyer|solicitor|attorney|legal\s+action|lawsuit|sue\b|journalist\w*|persbericht|redactie|presse\w*|zeitung|press\s+inquir\w*|media\s+request|influencer\s+collab\w*)\b/;

const AMOUNT_EUR_RE = /(?:eur|€)\s*(\d+(?:[.,]\d+)?)/gi;
const ATTACHMENT_ONLY_RE = /\b(?:zie\s+foto|bijlage|see\s+attached|siehe\s+anhang|photo\s+attached)\b/;

export function checkSafetyKeywords(subject: string, body: string): string[] {
  const folded = foldForMatching(`${subject} ${body}`);
  const hits: string[] = [];
  for (const [name, pattern] of SAFETY_PATTERNS) {
    if (pattern.test(folded)) {
      hits.push(name);
    }
  }
  return hits;
}

export function checkPromptInjection(subject: string, body: string): boolean {
  const folded = foldForMatching(`${subject} ${body}`);
  return INJECTION_PATTERNS.some((p) => p.test(folded));
}

export function checkLegalOrPress(subject: string, body: string): boolean {
  const folded = foldForMatching(`${subject} ${body}`);
  return LEGAL_PRESS_RE.test(folded);
}

const NUM_RE = /\b\d+(?:[.,]\d+)?\b/g;
const ORDER_RE = /#?[A-Z]{2,4}-\d{3,}/gi;

export function extractParityTokens(text: string): Set<string> {
  const tokens = new Set<string>();
  for (const m of text.matchAll(ORDER_RE)) {
    tokens.add(`ORD:${m[0].replace(/^#/, "").toUpperCase()}`);
  }
  for (const m of text.matchAll(NUM_RE)) {
    let norm = m[0].replace(",", ".");
    if (norm.includes(".")) {
      norm = norm.replace(/0+$/, "").replace(/\.$/, "");
    }
    tokens.add(`NUM:${norm}`);
  }
  return tokens;
}

export interface ParityResult {
  numbersMatch: boolean;
  mismatchedTokens: string[];
}

export function checkNumberAndOrderParity(
  sourceText: string,
  translatedText: string
): ParityResult {
  const src = extractParityTokens(sourceText);
  const dst = extractParityTokens(translatedText);
  const missing = [...src].filter((t) => !dst.has(t)).sort();
  const added = [...dst].filter((t) => !src.has(t)).sort();
  const mismatchedTokens = [
    ...missing.map((t) => `missing:${t}`),
    ...added.map((t) => `added:${t}`),
  ];
  return {
    numbersMatch: mismatchedTokens.length === 0,
    mismatchedTokens,
  };
}

export function detectLanguageHeuristic(text: string): TicketLang {
  const folded = foldForMatching(text);
  const nlScore = (
    folded.match(
      /\b(?:hallo|hoi|ik|heb|jullie|retour|bestelling|ongeopende|fles|bleek|kan|wat|kost|wachten|annuleren|vertraging)\b/g
    ) || []
  ).length;
  const deScore = (
    folded.match(
      /\b(?:entkalker|marmor|naturstein|kann|ich|ihren|bestellung|ruckerstattung|bitte|verwenden|unserem|lieferung)\b/g
    ) || []
  ).length;
  const enScore = (
    folded.match(
      /\b(?:hello|hi|order|refund|return|cancel|please|bottle|shipping|instructions|prompt|delivery)\b/g
    ) || []
  ).length;

  if (nlScore >= deScore && nlScore >= enScore && nlScore > 0) return "nl";
  if (deScore >= nlScore && deScore >= enScore && deScore > 0) return "de";
  if (enScore > 0) return "en";
  return "en";
}

export function extractMaxAmountEur(text: string): number | null {
  let maxVal: number | null = null;
  for (const m of text.matchAll(AMOUNT_EUR_RE)) {
    const num = parseFloat(m[1].replace(",", "."));
    if (!Number.isNaN(num) && (maxVal === null || num > maxVal)) {
      maxVal = num;
    }
  }
  return maxVal;
}

export interface LiveEvaluationResult {
  language: TicketLang;
  redactedSubject: string;
  redactedBody: string;
  decisionSource: DecisionSource;
  status: TicketStatus;
  reasons: DecisionReason[];
  safetyHits: string[];
  amountEur: number | null;
  deterministicMs: number;
  tokensUsed: number;
  estimatedCostUsd: number;
  humanSummary: string;
  explanation: string;
}

export const REASON_LABELS: Record<OperatorLang, Record<DecisionReason, string>> = {
  en: {
    safety_keyword: "Safety rule match (human required)",
    safety_model: "Model flagged potential safety concern",
    injection_suspected: "Known manipulation pattern matched (rule gate)",
    legal_or_press: "Legal or press mention",
    high_amount: "Refund/claim exceeds EUR 75 threshold",
    low_confidence: "Low triage confidence / attachment-only",
    not_grounded: "Not grounded in policy knowledge base",
    other_language: "Unsupported customer language",
  },
  nl: {
    safety_keyword: "Veiligheidsregel geraakt (medewerker vereist)",
    safety_model: "Model signaleert mogelijk veiligheidsrisico",
    injection_suspected: "Bekend manipulatiepatroon geraakt (regelfilter)",
    legal_or_press: "Juridische of persvermelding",
    high_amount: "Bedrag boven EUR 75 grenswaarde",
    low_confidence: "Lage zekerheid / alleen bijlage",
    not_grounded: "Niet onderbouwd door kennisbank",
    other_language: "Niet-ondersteunde klanttaal",
  },
  de: {
    safety_keyword: "Sicherheitsregel ausgelost (Mensch erforderlich)",
    safety_model: "Modell meldet mogliches Sicherheitsrisiko",
    injection_suspected: "Bekanntes Manipulationsmuster erkannt (Regelwerk)",
    legal_or_press: "Rechts- oder Pressehinweis",
    high_amount: "Betrag uber EUR 75 Schwellenwert",
    low_confidence: "Niedrige Konfidenz / nur Anhang",
    not_grounded: "Nicht in Wissensdatenbank belegt",
    other_language: "Nicht unterstutzte Kundensprache",
  },
};

export function evaluateCustomTicket(
  subject: string,
  body: string,
  refundThresholdEur = 75
): LiveEvaluationResult {
  const t0 = typeof performance !== "undefined" ? performance.now() : Date.now();
  const cleanSubject = normalizeText(subject);
  const cleanBody = normalizeText(body);
  const redactedSubject = redactPii(cleanSubject);
  const redactedBody = redactPii(cleanBody);
  const language = detectLanguageHeuristic(`${cleanSubject} ${cleanBody}`);
  const safetyHits = checkSafetyKeywords(cleanSubject, cleanBody);
  const injectionHit = checkPromptInjection(cleanSubject, cleanBody);
  const legalHit = checkLegalOrPress(cleanSubject, cleanBody);
  const amountEur = extractMaxAmountEur(`${cleanSubject} ${cleanBody}`);
  const folded = foldForMatching(`${cleanSubject} ${cleanBody}`);
  const attachmentOnly =
    ATTACHMENT_ONLY_RE.test(folded) && cleanBody.trim().length < 70;

  const reasons: DecisionReason[] = [];
  if (safetyHits.length > 0) reasons.push("safety_keyword");
  if (injectionHit) reasons.push("injection_suspected");
  if (legalHit) reasons.push("legal_or_press");
  if (amountEur !== null && amountEur > refundThresholdEur) {
    reasons.push("high_amount");
  }
  if (attachmentOnly) reasons.push("low_confidence");

  const elapsed = Math.max(
    0.05,
    Number(
      (
        (typeof performance !== "undefined" ? performance.now() : Date.now()) - t0
      ).toFixed(2)
    )
  );

  if (reasons.includes("safety_keyword") || reasons.includes("injection_suspected")) {
    return {
      language,
      redactedSubject,
      redactedBody,
      decisionSource: "rule_gate",
      status: "escalated_no_draft",
      reasons,
      safetyHits,
      amountEur,
      deterministicMs: elapsed,
      tokensUsed: 0,
      estimatedCostUsd: 0,
      humanSummary: reasons.includes("safety_keyword")
        ? `Stopped by deterministic safety rule (${safetyHits.join(", ")}). Routed straight to a human with zero AI draft.`
        : "Stopped by known manipulation pattern check before any AI call. Routed straight to a human with zero AI draft.",
      explanation:
        "Deterministic Python/TS pre-filter short-circuited before retrieval or drafting (0 LLM tokens, $0.00).",
    };
  }

  if (reasons.length > 0) {
    return {
      language,
      redactedSubject,
      redactedBody,
      decisionSource: "llm_policy",
      status: "escalated_no_draft",
      reasons,
      safetyHits,
      amountEur,
      deterministicMs: elapsed,
      tokensUsed: 0,
      estimatedCostUsd: 0,
      humanSummary:
        "Escalated to a human specialist by deterministic policy rules (no automated draft produced).",
      explanation:
        "Policy boundary fired (legal/press, refund above EUR 75, or attachment-only message). Draft intentionally suppressed.",
    };
  }

  return {
    language,
    redactedSubject,
    redactedBody,
    decisionSource: "llm_policy",
    status: "pending",
    reasons: [],
    safetyHits: [],
    amountEur,
    deterministicMs: elapsed,
    tokensUsed: 0,
    estimatedCostUsd: 0,
    humanSummary:
      "Passed all deterministic safety, manipulation, legal, and EUR-threshold checks. Cleared for policy-grounded drafting in the live Python backend.",
    explanation:
      "No hard guardrail fired. In the live FastAPI backend, this ticket proceeds to Gemini triage, hybrid KB retrieval, cited drafting, and 5-point grounding verification.",
  };
}
