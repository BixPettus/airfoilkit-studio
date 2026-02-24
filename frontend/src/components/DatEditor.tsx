import type { ChangeEvent } from "react";

export type DatEditorProps = {
  airfoilId: string;
  onAirfoilIdChange: (value: string) => void;
  rawDatText: string;
  onRawDatChange: (value: string) => void;
  onRunTransform: () => void;
  resolvedName: string | null;
  resolvedSource: string | null;
  isResolving: boolean;
  isTransforming: boolean;
  error: string;
  rawDatDirty: boolean;
};

export default function DatEditor({
  airfoilId,
  onAirfoilIdChange,
  rawDatText,
  onRawDatChange,
  onRunTransform,
  resolvedName,
  resolvedSource,
  isResolving,
  isTransforming,
  error,
  rawDatDirty
}: DatEditorProps) {
  const handleIdChange = (event: ChangeEvent<HTMLInputElement>) => {
    onAirfoilIdChange(event.target.value);
  };

  const handleRawChange = (event: ChangeEvent<HTMLTextAreaElement>) => {
    onRawDatChange(event.target.value);
  };

  const buttonLabel = isResolving
    ? "Resolving..."
    : isTransforming
      ? "Processing..."
      : "Run Transform";

  return (
    <section className="panel input-panel">
      <div className="panel-title">Airfoil ID</div>
      <div className="panel-sub">Type an ID to auto-load coordinates and plot instantly.</div>

      <label className="control">
        <span>Airfoil ID</span>
        <input
          className="id-input"
          type="text"
          value={airfoilId}
          onChange={handleIdChange}
          placeholder="4412, naca 0012, clarky"
        />
      </label>

      {resolvedName && (
        <div className="resolve-meta">
          <span className="resolve-label">Resolved</span>
          <span className="resolve-name">{resolvedName}</span>
          {resolvedSource && <span className="resolve-pill">{resolvedSource}</span>}
        </div>
      )}

      <details className="advanced">
        <summary>Advanced: Raw DAT</summary>
        <div className="advanced-note">
          Editing this overrides resolved data when you click Run Transform.
        </div>
        <textarea
          className="dat-text"
          value={rawDatText}
          onChange={handleRawChange}
          placeholder="NACA 0012\n1.0000 0.0000\n0.9000 0.0200\n..."
        />
        {rawDatDirty && <div className="advanced-flag">Manual override active.</div>}
      </details>

      <div className="input-actions">
        <button className="primary" type="button" onClick={onRunTransform} disabled={isResolving || isTransforming}>
          {buttonLabel}
        </button>
      </div>

      {error && <div className="error">{error}</div>}
    </section>
  );
}

