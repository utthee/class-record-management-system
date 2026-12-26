import { useId } from "react";

const UNIT = 24;
const SIDE = 6; // units in one repeat, mirrored in both directions

/** Shapes that can fill one unit. a and b are colors. */
const SHAPES = [
  (a, b) => [["M0 0H24V24H0Z", a], ["M12 2L22 12L12 22L2 12Z", b]],
  (a, b) => [["M0 0H24L0 24Z", a], ["M24 0V24H0Z", b]],
  (a, b) => [["M0 0H24V24H0Z", b], ["M0 0L12 12L0 24ZM24 0L12 12L24 24Z", a]],
  (a, b) => [["M0 0H24V24H0Z", a], ["M0 4H24V8H0ZM0 16H24V20H0Z", b]],
  (a, b) => [["M0 0H24V24H0Z", b], ["M8 8H16V16H8Z", a]],
];

function buildTile({ base, light, dark, thread, seed }) {
  let state = seed || 1;
  const next = (max) => {
    state = Math.imul(state ^ (state >>> 15), 2246822519) >>> 0;
    state = (state ^ (state >>> 13)) >>> 0;
    return state % max;
  };
  const pairs = [[base, dark], [dark, light], [base, light], [light, dark], [dark, thread]];
  const half = SIDE / 2;
  const cells = [];
  for (let row = 0; row < half; row++) {
    for (let col = 0; col < half; col++) {
      const paths = SHAPES[next(SHAPES.length)](...pairs[next(pairs.length)]);
      for (const flipX of [false, true]) {
        for (const flipY of [false, true]) {
          const x = flipX ? (SIDE - col) * UNIT : col * UNIT;
          const y = flipY ? (SIDE - row) * UNIT : row * UNIT;
          cells.push({ paths, transform: `translate(${x} ${y}) scale(${flipX ? -1 : 1} ${flipY ? -1 : 1})` });
        }
      }
    }
  }
  return cells;
}

/** The woven band of a class. Decorative only. */
export default function Weave({ cover, className, scale = 1 }) {
  const id = useId();
  const size = UNIT * SIDE;
  return (
    <svg className={className} width="100%" height="100%" aria-hidden="true">
      <defs>
        <pattern id={id} width={size} height={size} patternUnits="userSpaceOnUse" patternTransform={`scale(${scale})`}>
          {buildTile(cover).map(({ paths, transform }, index) => (
            <g key={index} transform={transform}>
              {paths.map(([d, fill]) => <path key={d} d={d} fill={fill} />)}
            </g>
          ))}
        </pattern>
      </defs>
      <rect width="100%" height="100%" fill={`url(#${id})`} />
    </svg>
  );
}
