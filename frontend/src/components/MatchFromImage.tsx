import { useEffect, useMemo, useState } from "react";
import type { MatchCandidate, MatchResponse } from "../api";
import { matchAirfoilImage, resolveAirfoil } from "../api";
import { normalizeAndResampleForOverlay, parseDatPoints } from "../plotUtils";
import type { Point } from "../plotUtils";
import MatchOverlayPlot from "./MatchOverlayPlot";

type Props = {
  onLoadCandidate: (key: string) => void;
};

type Candidate = MatchCandidate & { score: number; alpha_y?: number };

function toPoints(raw: [number, number][]): Point[] {
  return raw.map(([x, y]) => ({ x, y }));
}

export default function MatchFromImage({ onLoadCandidate }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [topK, setTopK] = useState(10);
  const [isMatching, setIsMatching] = useState(false);
  const [error, setError] = useState("");
  const [extractedPoints, setExtractedPoints] = useState<Point[]>([]);
  const [matches, setMatches] = useState<Candidate[]>([]);
  const [nacaFit, setNacaFit] = useState<MatchResponse["naca_fit"]>(null);
  const [confidence, setConfidence] = useState(0);
  const [selected, setSelected] = useState<Candidate | null>(null);
  const [candidatePoints, setCandidatePoints] = useState<Point[]>([]);

  useEffect(() => {
    if (!file) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const combinedMatches = useMemo(() => {
    const items = matches.slice();
    if (nacaFit?.code) {
      items.push({
        key: nacaFit.key ?? `naca${nacaFit.code}`,
        name: nacaFit.name ?? `NACA ${nacaFit.code}`,
        score: nacaFit.score,
        source: nacaFit.source ?? "generated:naca4fit",
        alpha_y: nacaFit.alpha_y ?? 0
      });
    }
    return items.sort((a, b) => a.score - b.score);
  }, [matches, nacaFit]);

  const handleMatch = async () => {
    if (!file) {
      setError("Upload an image before matching.");
      return;
    }
    const safeTopK = Number.isFinite(topK) && topK > 0 ? Math.floor(topK) : 10;
    setError("");
    setIsMatching(true);
    setSelected(null);
    setCandidatePoints([]);

    try {
      const response = await matchAirfoilImage(file, safeTopK);
      setExtractedPoints(toPoints(response.extracted.pts));
      setMatches(response.matches);
      setNacaFit(response.naca_fit ?? null);
      setConfidence(response.confidence ?? 0);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Match failed.");
    } finally {
      setIsMatching(false);
    }
  };

  const handleSelect = async (candidate: Candidate) => {
    setSelected(candidate);
    setCandidatePoints([]);
    try {
      const data = await resolveAirfoil(candidate.key);
      const alpha = candidate.alpha_y ?? 0;
      const pointsPerSurface = extractedPoints.length
        ? Math.max(2, Math.floor((extractedPoints.length + 1) / 2))
        : 200;
      const normalized = normalizeAndResampleForOverlay(parseDatPoints(data.dat_text), pointsPerSurface);
      const points = normalized.map((point) => ({
        x: point.x,
        y: point.y + alpha
      }));
      setCandidatePoints(points);
    } catch {
      setCandidatePoints([]);
    }
  };

  return (
    <>
      <section className="panel match-input">
        <div className="panel-title">Image Input</div>
        <div className="panel-sub">Upload a plot screenshot (PNG/JPG).</div>
        <label className="dropzone">
          <input
            type="file"
            accept="image/png,image/jpeg"
            onChange={(event) => {
              const selectedFile = event.target.files?.[0] ?? null;
              setFile(selectedFile);
            }}
          />
          <span>{file ? file.name : "Drop or click to upload"}</span>
        </label>
        {previewUrl && (
          <div className="preview">
            <img src={previewUrl} alt="Airfoil preview" />
          </div>
        )}
        <label className="control">
          <span>Top Matches</span>
          <input
            type="number"
            min={1}
            max={25}
            value={topK}
            onChange={(event) => {
              const value = Number(event.target.value);
              setTopK(Number.isFinite(value) ? value : 10);
            }}
          />
        </label>
        <button className="primary" type="button" onClick={handleMatch} disabled={isMatching}>
          {isMatching ? "Matching..." : "Match"}
        </button>
        {error && <div className="error">{error}</div>}
      </section>

      <section className="panel match-plot">
        <div className="panel-title">Overlay Preview</div>
        <div className="panel-sub">Extracted outline vs selected candidate.</div>
        <MatchOverlayPlot
          extracted={extractedPoints}
          candidate={candidatePoints}
          emptySubtitle="Upload an image and run matching to see overlays."
        />
        <div className="match-meta">
          <div>
            <span className="meta-label">Confidence</span>
            <span className="meta-value mono">{confidence.toFixed(3)}</span>
          </div>
          {selected && (
            <button className="secondary" type="button" onClick={() => onLoadCandidate(selected.key)}>
              Load as current airfoil
            </button>
          )}
        </div>
      </section>

      <section className="panel match-results">
        <div className="panel-title">Top Matches</div>
        <div className="panel-sub">Select a candidate to overlay.</div>
        <div className="match-list">
          {combinedMatches.length === 0 && <div className="match-empty">No matches yet.</div>}
          {combinedMatches.map((candidate) => {
            const isSelected = selected?.key === candidate.key;
            return (
              <button
                key={candidate.key}
                type="button"
                className={`match-row ${isSelected ? "selected" : ""}`}
                onClick={() => handleSelect(candidate)}
              >
                <div>
                  <div className="match-name">{candidate.name}</div>
                  <div className="match-source">{candidate.source}</div>
                </div>
                <div className="match-score mono">{candidate.score.toFixed(4)}</div>
              </button>
            );
          })}
        </div>
      </section>
    </>
  );
}
