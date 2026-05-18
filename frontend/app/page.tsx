"use client";

import { useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8080";

type Mode = "shorten" | "expand";

export default function Home() {
  const [mode, setMode] = useState<Mode>("shorten");

  // shorten state
  const [longUrl, setLongUrl] = useState("");
  const [shortUrl, setShortUrl] = useState("");
  const [shortId, setShortId] = useState("");
  const [shortenError, setShortenError] = useState("");
  const [shortenLoading, setShortenLoading] = useState(false);
  const [copied, setCopied] = useState(false);

  // expand state
  const [shortInput, setShortInput] = useState("");
  const [originalUrl, setOriginalUrl] = useState("");
  const [expandError, setExpandError] = useState("");
  const [expandLoading, setExpandLoading] = useState(false);

  async function handleShorten(e: { preventDefault(): void }) {
    e.preventDefault();
    setShortenError("");
    setShortUrl("");
    setShortId("");
    setCopied(false);
    setShortenLoading(true);
    try {
      const res = await fetch(`${API_BASE}/shorten`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: longUrl }),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data?.detail ?? `Error ${res.status}`);
      }
      const data = await res.json();
      setShortUrl(data.short_url);
      setShortId(data.short_id);
    } catch (err: unknown) {
      setShortenError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setShortenLoading(false);
    }
  }

  async function handleExpand(e: { preventDefault(): void }) {
    e.preventDefault();
    setExpandError("");
    setOriginalUrl("");
    setExpandLoading(true);
    try {
      const raw = shortInput.trim();
      // accept either a full short URL or just the short code
      const id = raw.includes("/") ? raw.split("/").pop()! : raw;
      const res = await fetch(`${API_BASE}/expand/${id}`);
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data?.detail ?? `Error ${res.status}`);
      }
      const data = await res.json();
      setOriginalUrl(data.original_url);
    } catch (err: unknown) {
      setExpandError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setExpandLoading(false);
    }
  }

  function copyToClipboard() {
    navigator.clipboard.writeText(shortUrl).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  }

  return (
    <main className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 flex items-center justify-center p-4">
      <div className="w-full max-w-lg">
        {/* Header */}
        <div className="text-center mb-8">
          <h1 className="text-4xl font-bold text-white mb-2">URL Shortener</h1>
          <p className="text-slate-400 text-sm">Shorten long URLs or expand short ones</p>
        </div>

        {/* Card */}
        <div className="bg-slate-800 rounded-2xl shadow-2xl border border-slate-700 overflow-hidden">
          {/* Tab switcher */}
          <div className="flex border-b border-slate-700">
            <button
              onClick={() => setMode("shorten")}
              className={`flex-1 py-4 text-sm font-semibold transition-colors ${
                mode === "shorten"
                  ? "bg-indigo-600 text-white"
                  : "text-slate-400 hover:text-white hover:bg-slate-700"
              }`}
            >
              Shorten URL
            </button>
            <button
              onClick={() => setMode("expand")}
              className={`flex-1 py-4 text-sm font-semibold transition-colors ${
                mode === "expand"
                  ? "bg-indigo-600 text-white"
                  : "text-slate-400 hover:text-white hover:bg-slate-700"
              }`}
            >
              Expand URL
            </button>
          </div>

          <div className="p-6">
            {/* Shorten panel */}
            {mode === "shorten" && (
              <form onSubmit={handleShorten} className="space-y-4">
                <div>
                  <label className="block text-slate-300 text-sm font-medium mb-2">
                    Original URL
                  </label>
                  <input
                    type="url"
                    required
                    value={longUrl}
                    onChange={(e) => setLongUrl(e.target.value)}
                    placeholder="https://example.com/very/long/url"
                    className="w-full bg-slate-900 border border-slate-600 rounded-lg px-4 py-3 text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent text-sm"
                  />
                </div>

                <button
                  type="submit"
                  disabled={shortenLoading}
                  className="w-full bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold py-3 rounded-lg transition-colors text-sm"
                >
                  {shortenLoading ? "Shortening..." : "Shorten"}
                </button>

                {shortenError && (
                  <div className="bg-red-900/40 border border-red-700 rounded-lg px-4 py-3 text-red-300 text-sm">
                    {shortenError}
                  </div>
                )}

                {shortUrl && (
                  <div className="bg-slate-900 border border-slate-600 rounded-lg p-4 space-y-3">
                    <p className="text-slate-400 text-xs font-medium uppercase tracking-wide">
                      Short URL
                    </p>
                    <div className="flex items-center gap-2">
                      <span className="text-indigo-400 font-mono text-sm break-all flex-1">
                        {shortUrl}
                      </span>
                      <button
                        type="button"
                        onClick={copyToClipboard}
                        className="shrink-0 bg-slate-700 hover:bg-slate-600 text-slate-300 text-xs px-3 py-1.5 rounded-md transition-colors"
                      >
                        {copied ? "Copied!" : "Copy"}
                      </button>
                    </div>
                    <p className="text-slate-500 text-xs">
                      Short code: <span className="font-mono text-slate-300">{shortId}</span>
                    </p>
                  </div>
                )}
              </form>
            )}

            {/* Expand panel */}
            {mode === "expand" && (
              <form onSubmit={handleExpand} className="space-y-4">
                <div>
                  <label className="block text-slate-300 text-sm font-medium mb-2">
                    Short URL or Code
                  </label>
                  <input
                    type="text"
                    required
                    value={shortInput}
                    onChange={(e) => setShortInput(e.target.value)}
                    placeholder="http://localhost:8080/abc123 or abc123"
                    className="w-full bg-slate-900 border border-slate-600 rounded-lg px-4 py-3 text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent text-sm"
                  />
                  <p className="text-slate-500 text-xs mt-1.5">
                    Paste the full short URL or just the short code
                  </p>
                </div>

                <button
                  type="submit"
                  disabled={expandLoading}
                  className="w-full bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed text-white font-semibold py-3 rounded-lg transition-colors text-sm"
                >
                  {expandLoading ? "Expanding..." : "Expand"}
                </button>

                {expandError && (
                  <div className="bg-red-900/40 border border-red-700 rounded-lg px-4 py-3 text-red-300 text-sm">
                    {expandError}
                  </div>
                )}

                {originalUrl && (
                  <div className="bg-slate-900 border border-slate-600 rounded-lg p-4 space-y-3">
                    <p className="text-slate-400 text-xs font-medium uppercase tracking-wide">
                      Original URL
                    </p>
                    <a
                      href={originalUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-indigo-400 font-mono text-sm break-all hover:underline block"
                    >
                      {originalUrl}
                    </a>
                  </div>
                )}
              </form>
            )}
          </div>
        </div>

      </div>
    </main>
  );
}
