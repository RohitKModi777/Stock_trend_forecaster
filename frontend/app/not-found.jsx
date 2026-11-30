import Link from "next/link";

export default function NotFound() {
  return (
    <main className="boot">
      <p className="kicker">StockTrend</p>
      <h1 className="serif">This page is not on the desk.</h1>
      <Link className="btn btn-primary" href="/">Back to the start</Link>
    </main>
  );
}
