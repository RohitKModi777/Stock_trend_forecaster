"use client";

export default function RootError({ error, reset }) {
  return (
    <main className="boot">
      <h1 className="serif">The page could not be shown.</h1>
      <p className="muted">{error?.message || "Something interrupted this view."}</p>
      <button className="btn btn-primary" type="button" onClick={reset}>Try again</button>
    </main>
  );
}
