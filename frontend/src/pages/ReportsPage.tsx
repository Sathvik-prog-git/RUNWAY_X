import { useState } from "react";
import { Download, FileJson, FileSpreadsheet, Loader2, Printer } from "lucide-react";
import Panel from "../components/ui/Panel.jsx";
import { BTN_GHOST, BTN_PRIMARY } from "../components/transactions/fieldStyles.js";
import { getTransactions } from "../services/transactionsApi.js";
import { getForecast } from "../services/forecastApi";
import type { Transaction } from "../types/api";

function downloadBlob(content: string, filename: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function escapeCsv(value: unknown): string {
  const s = String(value ?? "");
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

export default function ReportsPage() {
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function handleExportCsv() {
    setBusy("csv");
    setMessage("");
    setError("");
    try {
      const txs: Transaction[] = await getTransactions();
      const lines = [
        "transaction_id,party,type,amount,invoice_date,due_date,payment_date,status",
        ...txs.map((t) =>
          [t.transactionId, t.party, t.type, t.amount, t.invoiceDate, t.dueDate, t.paymentDate ?? "", t.status]
            .map(escapeCsv)
            .join(",")
        ),
      ];
      downloadBlob(lines.join("\n") + "\n", `runwayx-transactions-${new Date().toISOString().slice(0, 10)}.csv`, "text/csv;charset=utf-8");
      setMessage(`Exported ${txs.length} transaction${txs.length !== 1 ? "s" : ""} to CSV.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to export CSV.");
    } finally {
      setBusy(null);
    }
  }

  async function handleExportForecast(days: number) {
    setBusy(`fc-${days}`);
    setMessage("");
    setError("");
    try {
      const fc = await getForecast(days, true);
      downloadBlob(
        JSON.stringify(fc, null, 2),
        `runwayx-forecast-${days}d-${fc.as_of}.json`,
        "application/json;charset=utf-8"
      );
      setMessage(`Exported ${days}-day forecast report (JSON).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to export forecast.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight">Reports</h1>
        <p className="mt-1 text-slate-200">Export real company transactions and forecast snapshots for audits or board reviews.</p>
      </header>

      {message && <p role="status" className="rounded-lg border border-good/40 bg-good/10 p-3 text-sm text-good">{message}</p>}
      {error && <p role="alert" className="rounded-lg border border-bad/40 bg-bad/10 p-3 text-sm text-red-200">{error}</p>}

      <div className="grid gap-4 md:grid-cols-3">
        <Panel title="Transactions Ledger (CSV)" icon={FileSpreadsheet}>
          <p className="text-sm text-slate-300">Download all company transactions in RFC-4180 CSV format compatible with Excel and re-import.</p>
          <button type="button" disabled={busy !== null} onClick={handleExportCsv} className={`${BTN_PRIMARY} mt-4 w-full`}>
            {busy === "csv" ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
            Download CSV
          </button>
        </Panel>

        <Panel title="Cash-Flow Forecast (JSON)" icon={FileJson}>
          <p className="text-sm text-slate-300">Export daily projected balances, assumptions, and ML-adjusted dates for downstream tools.</p>
          <div className="mt-4 flex gap-2">
            <button type="button" disabled={busy !== null} onClick={() => handleExportForecast(30)} className={`${BTN_GHOST} flex-1`}>
              30d
            </button>
            <button type="button" disabled={busy !== null} onClick={() => handleExportForecast(90)} className={`${BTN_GHOST} flex-1`}>
              90d
            </button>
          </div>
        </Panel>

        <Panel title="Print View" icon={Printer}>
          <p className="text-sm text-slate-300">Use your browser's print dialog to save the current report view as a PDF document.</p>
          <button type="button" onClick={() => window.print()} className={`${BTN_GHOST} mt-4 w-full`}>
            <Printer className="h-4 w-4" /> Print / Save PDF
          </button>
        </Panel>
      </div>
    </div>
  );
}
