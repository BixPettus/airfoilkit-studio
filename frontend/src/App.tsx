import { useEffect, useMemo, useRef, useState } from "react";
import "./styles.css";
import DatEditor from "./components/DatEditor";
import MatchHub from "./components/MatchHub";
import { ApiError, resolveAirfoil, transformAirfoil } from "./api";
import type { Metrics } from "./api";
import { buildPath, parseDatPoints } from "./plotUtils";
import type { Point } from "./plotUtils";

type PresetKey = "Custom" | "CFD (ANSYS/Fluent)" | "CAD (Fusion 360)" | "XFOIL/XFLR5";

type TeStrategy = "none" | "snap" | "pinch_blend";

type PresetConfig = {
  teStrategy: TeStrategy;
  snapTol: number;
  blendChord: number;
  pointsPerSurface: number;
};

const PRESETS: Record<PresetKey, PresetConfig> = {
  Custom: {
    teStrategy: "pinch_blend",
    snapTol: 0.0001,
    blendChord: 0.05,
    pointsPerSurface: 200
  },
  "CFD (ANSYS/Fluent)": {
    teStrategy: "pinch_blend",
    snapTol: 0.0001,
    blendChord: 0.05,
    pointsPerSurface: 300
  },
  "CAD (Fusion 360)": {
    teStrategy: "pinch_blend",
    snapTol: 0.0001,
    blendChord: 0.05,
    pointsPerSurface: 80
  },
  "XFOIL/XFLR5": {
    teStrategy: "snap",
    snapTol: 0.0001,
    blendChord: 0.05,
    pointsPerSurface: 200
  }
};

const DEFAULTS = PRESETS.Custom;

function formatMetric(value: number | undefined, digits = 4) {
  if (value === undefined || Number.isNaN(value)) {
    return "--";
  }
  return value.toFixed(digits);
}

function makeFileSafe(value: string) {
  const trimmed = value.trim() || "airfoil";
  return trimmed.replace(/[^\w.-]+/g, "_");
}

function Plot({ points }: { points: Point[] }) {
  const width = 640;
  const height = 360;
  const path = useMemo(() => buildPath(points, width, height), [points]);

  if (points.length < 2) {
    return (
      <div className="plot-empty">
        <div className="plot-empty-title">No plot yet</div>
        <div className="plot-empty-sub">
          Type an airfoil ID or provide a DAT file to see the profile.
        </div>
      </div>
    );
  }

  return (
    <svg className="plot" viewBox={`0 0 ${width} ${height}`} role="img">
      <defs>
        <linearGradient id="trace" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#5a7a62" />
          <stop offset="1" stopColor="#b07d3c" />
        </linearGradient>
      </defs>
      <rect className="plot-frame" x={8} y={8} width={width - 16} height={height - 16} />
      <path className="plot-grid" d="M40 40 H600" />
      <path className="plot-grid" d="M40 320 H600" />
      <path className="plot-grid" d="M40 40 V320" />
      <path className="plot-grid" d="M600 40 V320" />
      <path className="plot-line" d={path} />
    </svg>
  );
}

export default function App() {
  const [airfoilId, setAirfoilId] = useState("");
  const [rawDatText, setRawDatText] = useState("");
  const [rawDatDirty, setRawDatDirty] = useState(false);
  const [resolvedName, setResolvedName] = useState<string | null>(null);
  const [resolvedSource, setResolvedSource] = useState<string | null>(null);
  const [resolvedDatText, setResolvedDatText] = useState("");
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [datOut, setDatOut] = useState("");
  const [exportTextOut, setExportTextOut] = useState("");
  const [exportExt, setExportExt] = useState<"dat" | "txt">("dat");
  const [exportMime, setExportMime] = useState("text/plain");
  const [error, setError] = useState<string>("");
  const [isResolving, setIsResolving] = useState(false);
  const [isTransforming, setIsTransforming] = useState(false);
  const [transformTrigger, setTransformTrigger] = useState(0);

  const [preset, setPreset] = useState<PresetKey>("Custom");
  const [teStrategy, setTeStrategy] = useState<TeStrategy>(DEFAULTS.teStrategy);
  const [snapTol, setSnapTol] = useState(DEFAULTS.snapTol);
  const [blendChord, setBlendChord] = useState(DEFAULTS.blendChord);
  const [pointsPerSurface, setPointsPerSurface] = useState(DEFAULTS.pointsPerSurface);

  const resolveRequestId = useRef(0);
  const transformRequestId = useRef(0);
  const rawDatDirtyRef = useRef(rawDatDirty);

  useEffect(() => {
    rawDatDirtyRef.current = rawDatDirty;
  }, [rawDatDirty]);

  const plotSource = datOut || resolvedDatText || rawDatText;
  const plotPoints = useMemo(() => parseDatPoints(plotSource), [plotSource]);

  const applyPreset = (key: PresetKey) => {
    const values = PRESETS[key];
    setPreset(key);
    setTeStrategy(values.teStrategy);
    setSnapTol(values.snapTol);
    setBlendChord(values.blendChord);
    setPointsPerSurface(values.pointsPerSurface);
    triggerTransform();
  };

  const markCustom = () => {
    if (preset !== "Custom") {
      setPreset("Custom");
    }
  };

  const triggerTransform = () => {
    setTransformTrigger((value) => value + 1);
  };

  const handleAirfoilIdChange = (value: string) => {
    setAirfoilId(value);
    if (value.trim()) {
      setRawDatDirty(false);
    }
  };

  const handleLoadCandidate = (value: string) => {
    setRawDatDirty(false);
    setAirfoilId(value);
  };

  const handleRawDatChange = (value: string) => {
    setRawDatText(value);
    setRawDatDirty(true);
  };

  const handleRunTransform = () => {
    const manualOverride = rawDatDirty && rawDatText.trim().length > 0;
    const hasResolved = resolvedDatText.trim().length > 0;

    if (!manualOverride && !hasResolved) {
      if (!rawDatText.trim()) {
        setError("Type an airfoil ID or paste raw DAT before running.");
        return;
      }
    }

    setError("");
    triggerTransform();
  };

  const handleExport = () => {
    const exportText = exportTextOut || datOut;
    if (!exportText.trim()) {
      setError("Run a transform before exporting.");
      return;
    }
    const datHeader = datOut.split(/\r?\n/)[0] || "";
    const rawHeader = rawDatText.split(/\r?\n/)[0] || "";
    const nameLine = resolvedName || datHeader || rawHeader || "airfoil";
    const safeName = makeFileSafe(nameLine);
    const safePreset = makeFileSafe(preset);
    const ext = exportExt || "dat";
    const filename = `${safeName}_${safePreset}.${ext}`;
    const mime = exportMime || "text/plain";
    const blob = new Blob([exportText], { type: mime });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  useEffect(() => {
    const query = airfoilId.trim();
    if (!query) {
      resolveRequestId.current += 1;
      setResolvedName(null);
      setResolvedSource(null);
      setResolvedDatText("");
      if (!rawDatDirtyRef.current) {
        setRawDatText("");
      }
      setDatOut("");
      setMetrics(null);
      setExportTextOut("");
      setExportExt("dat");
      setExportMime("text/plain");
      setIsResolving(false);
      setError("");
      return;
    }

    const currentRequestId = resolveRequestId.current + 1;
    resolveRequestId.current = currentRequestId;

    const handle = window.setTimeout(async () => {
      setIsResolving(true);
      setError("");
      try {
        const data = await resolveAirfoil(query);
        if (currentRequestId !== resolveRequestId.current) {
          return;
        }
        setResolvedName(data.name);
        setResolvedSource(data.source);
        setResolvedDatText(data.dat_text);
        if (!rawDatDirtyRef.current) {
          setRawDatText(data.dat_text);
        }
        setIsResolving(false);
        triggerTransform();
      } catch (err) {
        if (currentRequestId !== resolveRequestId.current) {
          return;
        }
        setIsResolving(false);
        setResolvedName(null);
        setResolvedSource(null);
        setResolvedDatText("");
        setDatOut("");
        setMetrics(null);
        setExportTextOut("");
        setExportExt("dat");
        setExportMime("text/plain");

        if (err instanceof ApiError) {
          if (err.status === 503) {
            setError("Local library not initialized - run backend/scripts/bootstrap_uiuc.py");
            return;
          }
          if (err.status === 404) {
            setError("Airfoil not found in local library");
            return;
          }
        }
        setError(err instanceof Error ? err.message : "Resolve failed.");
      }
    }, 300);

    return () => window.clearTimeout(handle);
  }, [airfoilId]);

  useEffect(() => {
    const manualOverride = rawDatDirty && rawDatText.trim().length > 0;
    const sourceDat = manualOverride ? rawDatText : resolvedDatText || rawDatText;
    if (!sourceDat.trim()) {
      return;
    }

    const currentTransformId = transformRequestId.current + 1;
    transformRequestId.current = currentTransformId;
    setError("");
    setIsTransforming(true);

    const payload = {
      dat_text: sourceDat,
      preset: preset === "Custom" ? null : preset,
      options: {
        te_strategy: teStrategy,
        snap_tol: snapTol,
        blend_chord: blendChord,
        points_upper: pointsPerSurface,
        points_lower: pointsPerSurface,
        cosine_spacing: true
      }
    };

    transformAirfoil(payload)
      .then((data) => {
        if (currentTransformId !== transformRequestId.current) {
          return;
        }
        setDatOut(data.dat_text_out ?? "");
        setMetrics(data.metrics ?? null);
        setExportTextOut(data.export_text_out ?? "");
        setExportExt(data.export_ext ?? "dat");
        setExportMime(data.export_mime ?? "text/plain");
        setIsTransforming(false);
      })
      .catch((err) => {
        if (currentTransformId !== transformRequestId.current) {
          return;
        }
        setIsTransforming(false);
        setError(err instanceof Error ? err.message : "Transform failed.");
      });
  }, [transformTrigger]);

  return (
    <div className="app">
      <header className="topbar">
        <div>
          <div className="topbar-title">AirfoilKit Studio</div>
          <div className="topbar-sub">
            Engineering-grade airfoil normalization, matching, and export tooling.
          </div>
        </div>
      </header>

      <main className="workspace">
        <section className="grid main-grid">
          <DatEditor
            airfoilId={airfoilId}
            onAirfoilIdChange={handleAirfoilIdChange}
            rawDatText={rawDatText}
            onRawDatChange={handleRawDatChange}
            onRunTransform={handleRunTransform}
            resolvedName={resolvedName}
            resolvedSource={resolvedSource}
            isResolving={isResolving}
            isTransforming={isTransforming}
            error={error}
            rawDatDirty={rawDatDirty}
          />

          <section className="panel plot-panel">
            <div className="panel-title">Preview</div>
            <div className="panel-sub">Normalized and resampled output.</div>
            <Plot points={plotPoints} />
            <div className="metrics">
              <div className="metric-card">
                <div className="metric-label">Point Count</div>
                <div className="metric-value">{metrics ? metrics.point_count : "--"}</div>
              </div>
              <div className="metric-card">
                <div className="metric-label">TE Gap</div>
                <div className="metric-value">{formatMetric(metrics?.te_gap)}</div>
              </div>
              <div className="metric-card">
                <div className="metric-label">TE Thickness</div>
                <div className="metric-value">{formatMetric(metrics?.te_thickness)}</div>
              </div>
              <div className="metric-card">
                <div className="metric-label">Max Thickness %</div>
                <div className="metric-value">{formatMetric(metrics?.max_thickness_pct, 2)}</div>
              </div>
              <div className="metric-card">
                <div className="metric-label">Max Camber %</div>
                <div className="metric-value">{formatMetric(metrics?.max_camber_pct, 2)}</div>
              </div>
            </div>
          </section>

          <section className="panel control-panel">
            <div className="panel-title">Presets and Controls</div>
            <div className="panel-sub">Tune trailing edge closure and point density.</div>

            <label className="control">
              <span>Preset</span>
              <select value={preset} onChange={(event) => applyPreset(event.target.value as PresetKey)}>
                {Object.keys(PRESETS).map((key) => (
                  <option key={key} value={key}>
                    {key}
                  </option>
                ))}
              </select>
            </label>

            <label className="control">
              <span>TE Strategy</span>
              <select
                value={teStrategy}
                onChange={(event) => {
                  markCustom();
                  setTeStrategy(event.target.value as TeStrategy);
                  triggerTransform();
                }}
              >
                <option value="none">none</option>
                <option value="snap">snap</option>
                <option value="pinch_blend">pinch_blend</option>
              </select>
            </label>

            <label className="control">
              <span>TE Closure (snap tolerance)</span>
              <div className="range-row">
                <input
                  type="range"
                  min={0}
                  max={0.01}
                  step={0.0001}
                  value={snapTol}
                  onChange={(event) => {
                    markCustom();
                    setSnapTol(Number(event.target.value));
                    triggerTransform();
                  }}
                />
                <span className="range-value mono">{snapTol.toFixed(4)}</span>
              </div>
            </label>

            <label className="control">
              <span>Blend Chord %</span>
              <div className="range-row">
                <input
                  type="range"
                  min={0.01}
                  max={0.2}
                  step={0.005}
                  value={blendChord}
                  onChange={(event) => {
                    markCustom();
                    setBlendChord(Number(event.target.value));
                    triggerTransform();
                  }}
                />
                <span className="range-value mono">{(blendChord * 100).toFixed(1)}%</span>
              </div>
            </label>

            <label className="control">
              <span>Points Per Surface</span>
              <div className="range-row">
                <input
                  type="range"
                  min={40}
                  max={400}
                  step={10}
                  value={pointsPerSurface}
                  onChange={(event) => {
                    markCustom();
                    setPointsPerSurface(Number(event.target.value));
                    triggerTransform();
                  }}
                />
                <span className="range-value mono">{pointsPerSurface}</span>
              </div>
            </label>

            <button className="secondary" type="button" onClick={handleExport}>
              {preset === "CFD (ANSYS/Fluent)" ? "Export TXT File" : "Export DAT"}
            </button>
          </section>

          <MatchHub onLoadCandidate={handleLoadCandidate} />
        </section>
      </main>
    </div>
  );
}
