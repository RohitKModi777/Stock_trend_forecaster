"use client";

import { useMarket } from "./MarketProvider";
import { MODEL_BLEND } from "../lib/assets";
import { money, signedMoney, toneForNumber } from "../lib/format";

export function ModelsView() {
  const { ticker, predict, pending, errors } = useMarket();
  const currency = predict?.currency || "$";
  const current = Number(predict?.current_close);

  return (
    <>
      <header className="page-head">
        <div>
          <p className="kicker">Models · <span className="ticker-badge">{ticker}</span></p>
          <h1 className="page-title">Three Models, One Weighted Blend</h1>
          <p className="page-sub">The active ensemble combines Google TimesFM 3.0 (40%), trained LSTM sequence network (35%), and ARIMA (25%). Stored forecasts are tracked against settled closes on the forecast and history logs.</p>
        </div>
      </header>
      {!predict && pending.predict && <div className="skeleton sk-block" />}
      {errors.predict && !predict && <p className="form-error">{errors.predict}</p>}
      {predict && (
        <div className="spread card">
          {[
            ["Last close", current, false],
            ...MODEL_BLEND.map((model) => [model.label, predict.predictions?.[model.key], false]),
            ["Ensemble", predict.predictions?.ensemble, true],
          ].map(([label, value, featured]) => (
            <div className="model-line" key={label}>
              <span>{label}</span>
              <strong>{money(currency, value)}</strong>
              <em className={`delta delta-${label === "Last close" ? "flat" : toneForNumber(Number(value) - current)}`}>
                {label === "Last close" ? "Reference" : signedMoney(currency, Number(value) - current)}
              </em>
              {featured && <i />}
            </div>
          ))}
          <p className="footnote">{predict.confidence_note} TimesFM 3.0 foundation model, LSTM, and ARIMA active in blend.</p>
        </div>
      )}
    </>
  );
}
