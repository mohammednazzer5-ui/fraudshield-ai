
"use client";

import { useEffect, useState } from "react";

type Metrics = {
  dataset: string;
  algorithm: string;
  total_transactions: number;
  training_rows: number;
  validation_rows: number;
  test_rows: number;
  accuracy: number;
  precision: number;
  recall: number;
  f1_score: number;
  average_precision: number;
  roc_auc: number;
  threshold: number;
  confusion_matrix: number[][];
};

export default function BenchmarkPage() {
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch("/api/benchmark/metrics", {
      credentials: "same-origin",
      cache: "no-store",
    })
      .then((response) => {
        if (!response.ok) {
          throw new Error(
            "Sign in to FraudShield AI or check the backend."
          );
        }
        return response.json();
      })
      .then(setMetrics)
      .catch((err) => setError(err.message));
  }, []);

  if (error) {
    return (
      <main className="p-10">
        <p>{error}</p>
        <a className="text-teal-700" href="/">
          Return to dashboard
        </a>
      </main>
    );
  }

  if (!metrics) {
    return <div className="p-10">Loading model analytics...</div>;
  }

  const cards = [
    ["Accuracy", metrics.accuracy],
    ["Precision", metrics.precision],
    ["Recall", metrics.recall],
    ["F1 Score", metrics.f1_score],
    ["Average Precision", metrics.average_precision],
    ["ROC-AUC", metrics.roc_auc],
  ] as const;

  const [[tn, fp], [fn, tp]] = metrics.confusion_matrix;

  return (
    <main className="min-h-screen bg-slate-100 p-6 md:p-10">
      <div className="mx-auto max-w-7xl space-y-6">

        <a href="/" className="text-teal-700 font-semibold">
          ← Back to FraudShield AI
        </a>

        <header>
          <p className="text-sm font-semibold text-teal-700">
            FRAUDSHIELD AI
          </p>
          <h1 className="text-3xl font-bold">
            Machine Learning Analytics
          </h1>
          <p className="text-slate-500 mt-2">
            {metrics.dataset} — {metrics.algorithm}
          </p>
        </header>

        <div className="grid grid-cols-2 lg:grid-cols-3 gap-4">
          {cards.map(([label, value]) => (
            <div
              key={label}
              className="rounded-xl border bg-white p-5 shadow-sm"
            >
              <p className="text-sm text-slate-500">{label}</p>
              <p className="text-3xl font-bold text-teal-700 mt-3">
                {(value * 100).toFixed(2)}%
              </p>

              <div className="mt-4 h-2 rounded-full bg-slate-200">
                <div
                  className="h-2 rounded-full bg-teal-600"
                  style={{ width: `${value * 100}%` }}
                />
              </div>
            </div>
          ))}
        </div>

        <section className="bg-white border rounded-xl p-6">
          <h2 className="text-xl font-bold mb-5">
            Dataset and Training
          </h2>

          <div className="grid grid-cols-2 lg:grid-cols-4 gap-6">
            {[
              ["Total transactions", metrics.total_transactions],
              ["Training rows", metrics.training_rows],
              ["Validation rows", metrics.validation_rows],
              ["Test rows", metrics.test_rows],
            ].map(([label, value]) => (
              <div key={label}>
                <p className="text-slate-500">{label}</p>
                <p className="text-2xl font-bold">
                  {value.toLocaleString()}
                </p>
              </div>
            ))}
          </div>
        </section>

        <section className="bg-white border rounded-xl p-6">
          <h2 className="text-xl font-bold mb-5">
            Confusion Matrix
          </h2>

          <div className="overflow-x-auto">
            <table className="w-full text-center border-collapse">
              <thead>
                <tr>
                  <th>Actual / Predicted</th>
                  <th>Legitimate</th>
                  <th>Fraud</th>
                </tr>
              </thead>

              <tbody>
                <tr>
                  <th>Legitimate</th>
                  <td className="bg-emerald-100 p-6">
                    <strong>{tn.toLocaleString()}</strong>
                    <p>Correctly identified</p>
                  </td>
                  <td className="bg-amber-100 p-6">
                    <strong>{fp.toLocaleString()}</strong>
                    <p>False positives</p>
                  </td>
                </tr>

                <tr>
                  <th>Fraud</th>
                  <td className="bg-red-100 p-6">
                    <strong>{fn.toLocaleString()}</strong>
                    <p>Missed fraud</p>
                  </td>
                  <td className="bg-emerald-100 p-6">
                    <strong>{tp.toLocaleString()}</strong>
                    <p>Detected fraud</p>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <div className="rounded-lg bg-amber-50 border border-amber-200 p-4">
          Historical benchmark results only. This model requires
          anonymized V1–V28 features and is not validated for live
          payment decisions.
        </div>

      </div>
    </main>
  );
}
