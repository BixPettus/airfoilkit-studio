export type Metrics = {
  point_count: number;
  te_gap: number;
  te_thickness: number;
  max_thickness_pct: number;
  max_camber_pct: number;
};

export type ResolveResponse = {
  name: string;
  dat_text: string;
  source: string;
};

export type TransformResponse = {
  dat_text_out: string;
  metrics: Metrics;
  export_text_out: string;
  export_ext: "dat" | "txt";
  export_mime: string;
};

export type TransformOptions = {
  te_strategy: "none" | "snap" | "pinch_blend";
  snap_tol: number;
  blend_chord: number;
  points_upper: number;
  points_lower: number;
  cosine_spacing: boolean;
};

export type TransformRequest = {
  name?: string | null;
  dat_text: string;
  preset?: string | null;
  options?: TransformOptions;
};

export type MatchCandidate = {
  key: string;
  name: string;
  score: number;
  alpha_y?: number;
  source: string;
};

export type MatchExtracted = {
  name: string;
  pts: [number, number][];
  metrics: Metrics;
};

export type MatchResponse = {
  extracted: MatchExtracted;
  matches: MatchCandidate[];
  naca_fit?: {
    code: string;
    score: number;
    alpha_y?: number;
    key?: string;
    name?: string;
    source?: string;
  } | null;
  confidence: number;
};

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const payload = await response.json();
    if (payload && typeof payload.detail === "string") {
      return payload.detail;
    }
  } catch {
    return response.statusText || "Request failed.";
  }
  return response.statusText || "Request failed.";
}

export async function resolveAirfoil(query: string): Promise<ResolveResponse> {
  const response = await fetch(`/api/airfoil/resolve?q=${encodeURIComponent(query)}`);
  if (!response.ok) {
    const message = await parseErrorMessage(response);
    throw new ApiError(message, response.status);
  }
  return (await response.json()) as ResolveResponse;
}

export async function transformAirfoil(payload: TransformRequest): Promise<TransformResponse> {
  const response = await fetch("/api/airfoil/transform", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });

  if (!response.ok) {
    const message = await parseErrorMessage(response);
    throw new ApiError(message, response.status);
  }

  return (await response.json()) as TransformResponse;
}

export async function matchAirfoilImage(file: File, topK: number): Promise<MatchResponse> {
  const form = new FormData();
  form.append("image", file);
  form.append("top_k", String(topK));

  const response = await fetch("/api/airfoil/match", {
    method: "POST",
    body: form
  });

  if (!response.ok) {
    const message = await parseErrorMessage(response);
    throw new ApiError(message, response.status);
  }

  return (await response.json()) as MatchResponse;
}

export async function matchAirfoilPoints(datText: string, topK: number): Promise<MatchResponse> {
  const response = await fetch("/api/airfoil/match_points", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ dat_text: datText, top_k: topK })
  });

  if (!response.ok) {
    const message = await parseErrorMessage(response);
    throw new ApiError(message, response.status);
  }

  return (await response.json()) as MatchResponse;
}

