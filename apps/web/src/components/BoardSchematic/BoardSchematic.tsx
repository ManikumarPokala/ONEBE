import { useId } from "react";

import { cx } from "../internal/cx";
import "./BoardSchematic.css";

/** x and y from 0 to 1 across the board (storyboard-scene.schema.json `$defs/point`). */
export type SchematicPoint = readonly [number, number];

/**
 * The parts of a `tactical_map` scene visual that the schematic draws. Structurally the same as
 * the contract, so a scene's `visual` can be passed in unchanged.
 */
export interface SchematicMap {
  title?: string;
  zones?: readonly {
    id: string;
    label?: string;
    polygon: readonly SchematicPoint[];
    style: "ground" | "building" | "cover" | "objective" | "danger" | "safe" | "water";
  }[];
  markers?: readonly {
    id: string;
    at: SchematicPoint;
    role: "ally" | "enemy" | "objective" | "item" | "point_of_interest";
    label?: string;
  }[];
  paths?: readonly {
    id: string;
    points: readonly SchematicPoint[];
    style: "movement" | "rotation" | "line_of_sight" | "throwable" | "retreat";
    label?: string;
  }[];
}

export interface BoardSchematicProps {
  map: SchematicMap;
  /** The text alternative: what the board shows, in a sentence or two (DESIGN_SYSTEM.md section 3). */
  description: string;
  className?: string;
}

const W = 640;
const H = 360;
const GRID = 40;

const px = ([x, y]: SchematicPoint): [number, number] => [x * W, y * H];
const pointsAttr = (points: readonly SchematicPoint[]) =>
  points
    .map(px)
    .map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`)
    .join(" ");

/**
 * An original schematic of a tactical map, drawn from the scene's visual spec in the brand's
 * visual language: a gridded board, plain zones, cover blocks, routes that end at a target ring.
 * Sides differ by shape as well as colour (side A circles, side B triangles). Never traced from a
 * game map (GAME_IP_POLICY guardrail 3). This is the design preview; the rendered frame comes from
 * the scene renderer (ADR 0007).
 */
export function BoardSchematic({ map, description, className }: BoardSchematicProps) {
  const id = useId().replace(/[^\w-]/g, "");
  const hatchDanger = `${id}-hatch-danger`;
  const hatchTarget = `${id}-hatch-target`;
  const arrow = `${id}-arrow`;
  const titleId = `${id}-title`;

  const grid = [];
  for (let x = GRID; x < W; x += GRID) grid.push(<line key={`v${String(x)}`} x1={x} y1={0} x2={x} y2={H} />);
  for (let y = GRID; y < H; y += GRID) grid.push(<line key={`h${String(y)}`} x1={0} y1={y} x2={W} y2={y} />);

  return (
    <svg
      className={cx("onebe-schematic", className)}
      viewBox={`0 0 ${String(W)} ${String(H)}`}
      role="img"
      aria-labelledby={titleId}
      focusable="false"
    >
      <title id={titleId}>{map.title ? `${map.title}. ${description}` : description}</title>
      <defs>
        <pattern id={hatchDanger} width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <line x1="0" y1="0" x2="0" y2="10" className="onebe-schematic__hatch-danger" />
        </pattern>
        <pattern id={hatchTarget} width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)">
          <line x1="0" y1="0" x2="0" y2="10" className="onebe-schematic__hatch-target" />
        </pattern>
        <marker id={arrow} viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
          <path d="M1 1L8 5L1 9" className="onebe-schematic__arrow" />
        </marker>
      </defs>
      <rect className="onebe-schematic__board" x="0" y="0" width={W} height={H} />
      <g className="onebe-schematic__grid">{grid}</g>

      {map.zones?.map((zone) => (
        <polygon
          key={zone.id}
          points={pointsAttr(zone.polygon)}
          className={`onebe-schematic__zone onebe-schematic__zone--${zone.style}`}
          fill={zone.style === "danger" ? `url(#${hatchDanger})` : zone.style === "objective" ? `url(#${hatchTarget})` : undefined}
        />
      ))}

      {map.paths?.map((path) => {
        const pts = path.points.map(px);
        const d = pts.map(([x, y], index) => `${index === 0 ? "M" : "L"}${x.toFixed(1)} ${y.toFixed(1)}`).join(" ");
        return (
          <path
            key={path.id}
            d={d}
            className={`onebe-schematic__path onebe-schematic__path--${path.style}`}
            markerEnd={path.style === "rotation" || path.style === "movement" || path.style === "retreat" ? `url(#${arrow})` : undefined}
          />
        );
      })}

      {map.markers?.map((marker) => {
        const [x, y] = px(marker.at);
        switch (marker.role) {
          case "ally":
            return <circle key={marker.id} cx={x} cy={y} r="9" className="onebe-schematic__ally" />;
          case "enemy":
            return (
              <polygon
                key={marker.id}
                points={`${x.toFixed(1)},${(y - 11).toFixed(1)} ${(x + 10).toFixed(1)},${(y + 7).toFixed(1)} ${(x - 10).toFixed(1)},${(y + 7).toFixed(1)}`}
                className="onebe-schematic__enemy"
              />
            );
          case "objective":
            return (
              <g key={marker.id}>
                <circle cx={x} cy={y} r="13" className="onebe-schematic__target-ring" />
                <circle cx={x} cy={y} r="4" className="onebe-schematic__target-centre" />
              </g>
            );
          case "item":
            return <rect key={marker.id} x={x - 6} y={y - 6} width="12" height="12" rx="2" className="onebe-schematic__item" />;
          default:
            return (
              <rect
                key={marker.id}
                x={x - 6}
                y={y - 6}
                width="12"
                height="12"
                transform={`rotate(45 ${x.toFixed(1)} ${y.toFixed(1)})`}
                className="onebe-schematic__poi"
              />
            );
        }
      })}

      <g className="onebe-schematic__labels">
        {map.zones?.map((zone) => {
          if (!zone.label) return null;
          const [cx, cy] = px([
            zone.polygon.reduce((sum, p) => sum + p[0], 0) / zone.polygon.length,
            zone.polygon.reduce((sum, p) => sum + p[1], 0) / zone.polygon.length,
          ]);
          return (
            <text key={zone.id} x={cx} y={cy} textAnchor="middle" dominantBaseline="middle" className="onebe-schematic__label onebe-schematic__label--zone">
              {zone.label}
            </text>
          );
        })}
        {map.paths?.map((path) => {
          if (!path.label) return null;
          const middle = path.points[Math.floor((path.points.length - 1) / 2)];
          const after = path.points[Math.floor((path.points.length - 1) / 2) + 1] ?? middle;
          if (!middle || !after) return null;
          const [x, y] = px([(middle[0] + after[0]) / 2, (middle[1] + after[1]) / 2]);
          return (
            <text key={path.id} x={x} y={y - 12} textAnchor="middle" className="onebe-schematic__label">
              {path.label}
            </text>
          );
        })}
        {map.markers?.map((marker) => {
          if (!marker.label) return null;
          const [x, y] = px(marker.at);
          const right = marker.at[0] < 0.8;
          return (
            <text
              key={marker.id}
              x={right ? x + 18 : x - 18}
              y={y + 4}
              textAnchor={right ? "start" : "end"}
              className="onebe-schematic__label"
            >
              {marker.label}
            </text>
          );
        })}
      </g>
    </svg>
  );
}
