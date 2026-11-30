export function money(currency, value) {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return "—";
  const locale = currency === "₹" ? "en-IN" : "en-US";
  const formatted = amount.toLocaleString(locale, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  return `${currency || ""}${formatted}`;
}

export function signedMoney(currency, value) {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return "—";
  if (amount === 0) return money(currency, 0);
  const sign = amount > 0 ? "+" : "−";
  return `${sign}${money(currency, Math.abs(amount))}`;
}

export function signedPct(value) {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return "—";
  if (amount === 0) return "0.00%";
  const sign = amount > 0 ? "+" : "−";
  return `${sign}${Math.abs(amount).toFixed(2)}%`;
}

export function volume(value) {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return "—";
  const abs = Math.abs(amount);
  if (abs >= 1e9) return `${(amount / 1e9).toFixed(2)}B`;
  if (abs >= 1e6) return `${(amount / 1e6).toFixed(2)}M`;
  if (abs >= 1e3) return `${(amount / 1e3).toFixed(1)}K`;
  return amount.toLocaleString("en-US");
}

export function rangePct(value, low, high) {
  const current = Number(value);
  const floor = Number(low);
  const ceiling = Number(high);
  if (![current, floor, ceiling].every(Number.isFinite) || ceiling === floor) return 50;
  return Math.min(100, Math.max(0, ((current - floor) / (ceiling - floor)) * 100));
}

export function toneForDirection(direction = "") {
  const label = String(direction).toUpperCase();
  if (label.includes("BULL") || label.includes("MOMENTUM")) return "up";
  if (label.includes("BEAR") || label.includes("REVERSION")) return "down";
  return "flat";
}

export function toneForNumber(value) {
  const amount = Number(value);
  if (!Number.isFinite(amount) || amount === 0) return "flat";
  return amount > 0 ? "up" : "down";
}

export function clock(date) {
  if (!(date instanceof Date) || Number.isNaN(date.getTime())) return "";
  return date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}
