import { useState } from "react";
import MatchFromImage from "./MatchFromImage";
import MatchFromPoints from "./MatchFromPoints";

type Props = {
  onLoadCandidate: (key: string) => void;
};

type Mode = "image" | "points";

export default function MatchHub({ onLoadCandidate }: Props) {
  const [mode, setMode] = useState<Mode>("image");

  return (
    <>
      <div className="match-header grid-span">
        <div>
          <div className="section-title">Match Unknown Airfoil</div>
          <div className="section-sub">Compare against UIUC library and best-fit NACA.</div>
        </div>
        <div
          className="match-toggle"
          style={
            {
              "--toggle-x": mode === "image" ? "0%" : "100%"
            } as React.CSSProperties
          }
        >
          <span className="match-toggle-indicator" aria-hidden="true" />
          <button
            type="button"
            className={`match-toggle-btn ${mode === "image" ? "active" : ""}`}
            onClick={() => setMode("image")}
            aria-pressed={mode === "image"}
          >
            Match from Image
          </button>
          <button
            type="button"
            className={`match-toggle-btn ${mode === "points" ? "active" : ""}`}
            onClick={() => setMode("points")}
            aria-pressed={mode === "points"}
          >
            Match from Points
          </button>
        </div>
      </div>
      {mode === "image" ? (
        <MatchFromImage onLoadCandidate={onLoadCandidate} />
      ) : (
        <MatchFromPoints onLoadCandidate={onLoadCandidate} />
      )}
    </>
  );
}
