import { useEffect, useRef } from "react";

export default function RangeSlider({ label = "", min = 0, max = 20, step = 1, value, onChange, postfix = " yrs" }) {
  const ref = useRef(null);

  useEffect(() => {
    if (!ref.current) return;
    const pct = ((value - min) / (max - min)) * 100;
    ref.current.style.setProperty("--pct", pct + "%");
  }, [value, min, max]);

  return (
    <div className="range-field">
      {label && <label>{label}</label>}
      <div className="range-wrap">
        <input
          ref={ref}
          type="range"
          min={min}
          max={max}
          step={step}
          value={value}
          onChange={e => onChange(Number(e.target.value))}
        />
        <div className="range-value">{value}{postfix}</div>
      </div>
    </div>
  );
}


