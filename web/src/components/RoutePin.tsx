// Route pins (Desktop B): white ring, colored core, white icon. Used inside an <svg>.
const ICONS = {
  plane: { d: 'M2 13.5l8-2.2V5.5a2 2 0 1 1 4 0v5.8l8 2.2v2l-8-1.6v4.3l2.5 1.8v1.5L12 20.6l-4.5.9V20l2.5-1.8v-4.3l-8 1.6z', filled: true },
  bed: { d: 'M3 18v-7h18v7M3 14.5h18M6.5 11V8.5h5V11', filled: false },
  home: { d: 'M4 11l8-6 8 6v8H4zM10 19v-5h4v5', filled: false },
}

export type PinIcon = keyof typeof ICONS

export function RoutePin(props: { x: number; y: number; icon: PinIcon; lit: boolean; size?: number }) {
  const r = props.size ?? 27
  const icon = ICONS[props.icon]
  const scale = (r / 27) * 0.75
  return (
    <g transform={`translate(${props.x} ${props.y})`}>
      <circle r={r} className="pin-ring" />
      <circle r={r * 0.7} className={props.lit ? 'pin-core pin-lit' : 'pin-core'} />
      <path
        transform={`translate(${-12 * scale} ${-12 * scale}) scale(${scale})`}
        d={icon.d}
        className={icon.filled ? 'pin-icon-fill' : 'pin-icon-line'}
      />
    </g>
  )
}
