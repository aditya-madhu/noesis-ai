import { useEffect, useRef } from "react";

// Orthographic projection of a toroidal spiral. Draw locally at the display's pixel ratio.
export function Field() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current!;
    function draw() {
      const width = canvas.clientWidth,
        height = canvas.clientHeight,
        dpr = window.devicePixelRatio || 1;
      canvas.width = width * dpr;
      canvas.height = height * dpr;
      const ctx = canvas.getContext("2d")!;
      ctx.scale(dpr, dpr);
      const scale = Math.min(width * 0.23, height * 0.42);
      for (let i = 0; i < 132; i++) {
        const u = (i * Math.PI) / 66;
        for (let j = 0; j < 42; j++) {
          const v = (j * Math.PI) / 21 + u * 1.5;
          const x = (1.05 + 0.45 * Math.cos(v)) * Math.cos(u);
          const y = (1.05 + 0.45 * Math.cos(v)) * Math.sin(u);
          const z = 0.55 * Math.sin(v) + 0.28 * Math.sin(2 * u);
          const py = y * 0.56 + z * 0.83;
          const depth = z * 0.56 - y * 0.83;
          ctx.fillStyle = "rgba(114,232,190," + (0.38 + depth * 0.24) + ")";
          ctx.beginPath();
          ctx.arc(
            width * 0.53 + (x * 0.91 - py * 0.42) * scale,
            height * 0.5 + (x * 0.42 + py * 0.91) * scale,
            Math.max(0.55, scale * 0.009),
            0,
            Math.PI * 2,
          );
          ctx.fill();
        }
      }
    }
    const observer = new ResizeObserver(draw);
    observer.observe(canvas);
    return () => observer.disconnect();
  }, []);
  return <canvas ref={ref} className="field" aria-hidden="true" />;
}
