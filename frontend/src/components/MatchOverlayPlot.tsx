import { useMemo } from "react";
import { buildPath, computeBounds, orientAirfoilForDisplay, splitUpperLower } from "../plotUtils";
import type { Point } from "../plotUtils";

type Props = {
  extracted: Point[];
  candidate: Point[];
  emptyTitle?: string;
  emptySubtitle?: string;
};

export default function MatchOverlayPlot({
  extracted,
  candidate,
  emptyTitle = "No match yet",
  emptySubtitle = "Upload data and run matching to see overlays."
}: Props) {
  const width = 640;
  const height = 360;

  const { extractedUpper, extractedLower, candidateUpper, candidateLower, bounds } = useMemo(() => {
    const extractedDisplay = orientAirfoilForDisplay(extracted);
    const candidateDisplay = orientAirfoilForDisplay(candidate);
    const extractedSplit = splitUpperLower(extractedDisplay);
    const candidateSplit = splitUpperLower(candidateDisplay);
    const allPoints = [
      extractedSplit.upper,
      extractedSplit.lower,
      candidateSplit.upper,
      candidateSplit.lower
    ].filter((set) => set.length > 0) as Point[][];
    const computedBounds = computeBounds(allPoints.length ? allPoints : [extractedDisplay]);
    return {
      extractedUpper: extractedSplit.upper,
      extractedLower: extractedSplit.lower,
      candidateUpper: candidateSplit.upper,
      candidateLower: candidateSplit.lower,
      bounds: computedBounds
    };
  }, [extracted, candidate]);

  const extractedUpperPath = buildPath(extractedUpper, width, height, bounds);
  const extractedLowerPath = buildPath(extractedLower, width, height, bounds);
  const candidateUpperPath = buildPath(candidateUpper, width, height, bounds);
  const candidateLowerPath = buildPath(candidateLower, width, height, bounds);

  if (!extracted.length) {
    return (
      <div className="plot-empty">
        <div className="plot-empty-title">{emptyTitle}</div>
        <div className="plot-empty-sub">{emptySubtitle}</div>
      </div>
    );
  }

  return (
    <svg className="plot overlay-plot" viewBox={`0 0 ${width} ${height}`} role="img">
      <rect className="plot-frame" x={8} y={8} width={width - 16} height={height - 16} />
      <path className="plot-grid" d="M40 40 H600" />
      <path className="plot-grid" d="M40 320 H600" />
      <path className="plot-grid" d="M40 40 V320" />
      <path className="plot-grid" d="M600 40 V320" />
      {extractedUpperPath && <path className="plot-line extracted" d={extractedUpperPath} />}
      {extractedLowerPath && <path className="plot-line extracted" d={extractedLowerPath} />}
      {candidateUpperPath && <path className="plot-line candidate" d={candidateUpperPath} />}
      {candidateLowerPath && <path className="plot-line candidate" d={candidateLowerPath} />}
    </svg>
  );
}
