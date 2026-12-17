
"use client";

import { useEffect, useState } from "react";
import {
  Activity,
  ShieldCheck,
  ShieldAlert,
  AlertTriangle,
  Play,
  Square,
  ArrowLeft,
} from "lucide-react";

type Transaction = {
  id: string;
  external_id: string;
  created: string;
  amount_cents: number;
  currency: string;
  score: number;
  decision: string;
  simulated: number;
};

type User = {
  email: string;
  role: string;
  csrf: string;
};

type Summary = {
  company: string;
  counts: Record<string, number>;
  open_cases: number;
};

async function api<T>(
  path: string,
  options?: RequestInit
): Promise<T> {
  const response = await fetch("/api" + path, {
    ...options,
    credentials: "same-origin",
    cache: "no-store",
  });

  if (!response.ok) {
    throw new Error(`API request failed: ${response.status}`);
  }

  return response.json();
}

export default function LiveMonitoring() {
  const [user, setUser] = useState<User | null>(null);
  const [transactions, setTransactions] =
    useState<Transaction[]>([]);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [running, setRunning] = useState(false);
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState("");
  const [lastUpdate, setLastUpdate] = useState("");
  const [generated, setGenerated] = useState(0);

  useEffect(() => {
    api<User>("/auth/me")
      .then((account) => {
        if (account.role !== "analyst") {
          setError("A business analyst account is required.");
          return;
        }
        setUser(account);
      })
      .catch(() => setError("Please sign in first."));
  }, []);

  // Refresh the monitoring feed every five seconds.
  useEffect(() => {
    if (!user) return;

    let active = true;
    let timer: ReturnType<typeof setTimeout>;

    async function refresh() {
      try {
        const [feed, totals] = await Promise.all([
          api<{ items: Transaction[] }>(
            "/business/transactions?limit=25"
          ),
          api<Summary>("/business/summary"),
        ]);

        if (!active) return;

        setTransactions(feed.items);
        setSummary(totals);
        setConnected(true);
        setLastUpdate(new Date().toLocaleTimeString());
      } catch {
        if (active) setConnected(false);
      }

      if (active) {
        timer = setTimeout(refresh, 5000);
      }
    }

    refresh();

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [user]);

  // Generate three new transactions every 15 seconds.
  useEffect(() => {
    if (!running || !user) return;

    let active = true;
    let timer: ReturnType<typeof setTimeout>;

    async function simulate() {
      try {
        const result = await api<{ created: number }>(
          "/business/simulate",
          {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-CSRF-Token": user!.csrf,
            },
            body: JSON.stringify({
              count: 3,
              suspicious_rate: 0.3,
            }),
          }
        );

        if (active) {
          setGenerated((previous) => previous + result.created);
        }
      } catch (err) {
        if (active) {
          setRunning(false);
          setError(
            err instanceof Error ? err.message : "Simulation failed"
          );
        }
        return;
      }

      if (active) {
        timer = setTimeout(simulate, 15000);
      }
    }

    simulate();

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [running, user]);

  const counts = summary?.counts || {};
  const approved = counts.approve || 0;
  const review = counts.review || 0;
  const blocked = counts.block || 0;
  const total = approved + review + blocked;

  const alerts = transactions
    .filter((transaction) => transaction.score >= 80)
    .slice(0, 5);

  const cards = [
    {
      title: "Total Transactions",
      value: total,
      icon: Activity,
      color: "text-blue-600",
    },
    {
      title: "Approved",
      value: approved,
      icon: ShieldCheck,
      color: "text-emerald-600",
    },
    {
      title: "Review Recommended",
      value: review,
      icon: AlertTriangle,
      color: "text-amber-600",
    },
    {
      title: "Block Recommended",
      value: blocked,
      icon: ShieldAlert,
      color: "text-red-600",
    },
  ];

  const riskColor = (score: number) =>
    score >= 80
      ? "bg-red-500"
      : score >= 40
      ? "bg-amber-500"
      : "bg-emerald-500";

  return (
    <main className="min-h-screen bg-slate-100 p-6 md:p-8">
      <div className="max-w-7xl mx-auto space-y-6">

        <a
          href="/"
          className="inline-flex items-center gap-2 text-teal-700"
        >
          <ArrowLeft size={16} />
          Back to Dashboard
        </a>

        <header className="flex flex-wrap justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold">
              Live Fraud Monitoring
            </h1>
            <p className="text-slate-500 mt-2">
              {summary?.company || "FraudShield AI"}
            </p>
          </div>

          <div className="flex flex-wrap gap-3 items-center">
            <span
              className={`rounded-full px-4 py-2 text-sm ${
                connected
                  ? "bg-emerald-100 text-emerald-700"
                  : "bg-red-100 text-red-700"
              }`}
            >
              {connected ? "Monitoring Active" : "Disconnected"}
            </span>

            <button
              disabled={!user || !connected}
              onClick={() => {
                setError("");
                setRunning(!running);
              }}
              className={`flex items-center gap-2 rounded-lg
                px-5 py-3 font-semibold text-white
                disabled:opacity-40 ${
                  running ? "bg-red-600" : "bg-teal-700"
                }`}
            >
              {running ? <Square size={16} /> : <Play size={16} />}
              {running ? "Stop Simulation" : "Start Simulation"}
            </button>
          </div>
        </header>

        {error && (
          <div className="bg-red-100 text-red-800 rounded-lg p-4">
            {error}
          </div>
        )}

        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {cards.map((card) => (
            <div
              key={card.title}
              className="bg-white border rounded-xl p-5 shadow-sm"
            >
              <card.icon className={card.color} size={24} />
              <p className="text-slate-500 mt-3">{card.title}</p>
              <p className="text-3xl font-bold mt-2">
                {card.value.toLocaleString()}
              </p>
            </div>
          ))}
        </div>

        <div className="bg-white rounded-xl border p-5
                        flex flex-wrap justify-between gap-4">
          <p>Generated this visit: <b>{generated}</b></p>
          <p>Open cases: <b>{summary?.open_cases || 0}</b></p>
          <p>Last update: <b>{lastUpdate || "Waiting..."}</b></p>
        </div>

        <div className="grid lg:grid-cols-3 gap-5">

          <section className="lg:col-span-2 bg-white border rounded-xl p-5">
            <h2 className="font-bold text-lg">
              Recent Transaction Risk Scores
            </h2>

            <div className="flex items-end gap-2 h-48 mt-8">
              {transactions
                .slice(0, 20)
                .reverse()
                .map((transaction) => (
                  <div
                    key={transaction.id}
                    className="flex-1 flex flex-col h-full justify-end"
                  >
                    <span className="text-xs text-center mb-1">
                      {transaction.score}
                    </span>

                    <div
                      title={`Risk score: ${transaction.score}/100`}
                      className={`rounded-t ${riskColor(transaction.score)}`}
                      style={{
                        height: `${Math.max(2, transaction.score)}%`,
                      }}
                    />
                  </div>
                ))}
            </div>
          </section>

          <section className="bg-white border rounded-xl p-5">
            <h2 className="font-bold text-lg text-red-600">
              High-Risk Alerts
            </h2>

            <div className="space-y-3 mt-4">
              {alerts.length === 0 && (
                <p className="text-slate-500">
                  No high-risk transactions in the recent feed.
                </p>
              )}

              {alerts.map((transaction) => (
                <div
                  key={transaction.id}
                  className="bg-red-50 border border-red-200 rounded-lg p-4"
                >
                  <p className="font-bold text-red-700">
                    Risk: {transaction.score}/100
                  </p>
                  <p>
                    {(transaction.amount_cents / 100).toFixed(2)}
                    {" "}{transaction.currency}
                  </p>
                  <p className="text-xs text-slate-500">
                    {transaction.external_id.slice(0, 16)}
                  </p>
                </div>
              ))}
            </div>
          </section>
        </div>

        <section className="bg-white border rounded-xl overflow-hidden">
          <div className="p-5 border-b">
            <h2 className="text-lg font-bold">
              Live Transaction Feed
            </h2>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead className="bg-slate-50">
                <tr>
                  <th>Transaction</th>
                  <th>Time</th>
                  <th>Amount</th>
                  <th>Risk Score</th>
                  <th>Decision</th>
                  <th>Source</th>
                </tr>
              </thead>

              <tbody>
                {transactions.map((transaction) => (
                  <tr key={transaction.id}>
                    <td>{transaction.external_id.slice(0, 16)}</td>
                    <td>
                      {new Date(transaction.created).toLocaleTimeString()}
                    </td>
                    <td>
                      {(transaction.amount_cents / 100).toFixed(2)}
                      {" "}{transaction.currency}
                    </td>
                    <td>
                      <span
                        className={`text-white px-3 py-1 rounded
                          ${riskColor(transaction.score)}`}
                      >
                        {transaction.score}/100
                      </span>
                    </td>
                    <td className="capitalize">
                      {transaction.decision}
                    </td>
                    <td>
                      {transaction.simulated ? "Simulation" : "API"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <p className="text-sm text-slate-500">
          Demo monitoring only. Recommendations do not block real payments.
        </p>

      </div>
    </main>
  );
}
