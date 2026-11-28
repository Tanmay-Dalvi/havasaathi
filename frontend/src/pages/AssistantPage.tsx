import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Bot, Send, ShieldAlert } from "lucide-react";
import { api } from "../services/api";
import type { AssistantChatResponse } from "../types/api";
import { assistantMessageSchema } from "../types/validation";

interface ChatTurn {
  role: "user" | "assistant";
  text: string;
  meta?: AssistantChatResponse;
}

const STARTER_PROMPTS = [
  "Is it a good time to go for a morning walk?",
  "How can I improve bedroom air quality cheaply?",
  "Should I open my windows this afternoon?",
  "How much CO2 might I avoid by switching my commute?",
];

export default function AssistantPage() {
  const prefsQuery = useQuery({ queryKey: ["preferences"], queryFn: api.getPreferences });
  const [input, setInput] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const askMutation = useMutation({
    mutationFn: async (message: string) => {
      const parsed = assistantMessageSchema.safeParse({ message });
      if (!parsed.success) {
        throw new Error(parsed.error.issues[0]?.message ?? "Enter a valid question");
      }
      return api.askAssistant({
        message: parsed.data.message,
        city: prefsQuery.data?.preferred_city,
        latitude: prefsQuery.data?.latitude,
        longitude: prefsQuery.data?.longitude,
      });
    },
    onSuccess: (resp, askedMessage) => {
      setErrorMsg(null);
      setTurns((prev) => [
        ...prev,
        { role: "user", text: askedMessage },
        { role: "assistant", text: resp.reply, meta: resp },
      ]);
      setInput("");
    },
    onError: (err) => setErrorMsg((err as Error).message),
  });

  const submitQuestion = (text: string) => {
    askMutation.mutate(text);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#14452f]">AI Clean-Air Assistant</h1>
        <p className="mt-1 text-sm text-[#43574c]">
          Grounded in your active location&apos;s environmental readings, clean-air forecast windows, and lifestyle profile — with deterministic fallback whenever external AI is unavailable.
        </p>
      </div>

      <section aria-label="Suggested Questions" className="flex flex-wrap gap-2">
        {STARTER_PROMPTS.map((prompt) => (
          <button
            key={prompt}
            type="button"
            disabled={askMutation.isPending}
            onClick={() => submitQuestion(prompt)}
            className="rounded-full border border-[#d5dfd7] bg-white px-3 py-1.5 text-xs font-medium text-[#14452f] hover:bg-[#e7f6f4]"
          >
            {prompt}
          </button>
        ))}
      </section>

      <section
        aria-label="Assistant Conversation"
        className="space-y-4 rounded-2xl border border-[#d5dfd7] bg-white p-5"
      >
        {turns.length === 0 ? (
          <div className="py-8 text-center text-sm text-[#43574c]">
            <Bot className="mx-auto h-8 w-8 text-[#0d7a72]" aria-hidden="true" />
            <p className="mt-2 font-medium text-[#13221a]">
              Ask a question about {prefsQuery.data?.preferred_city ?? "your city"}&apos;s air quality, routines, indoor protection, or commute options.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {turns.map((turn, idx) => (
              <div
                key={idx}
                className={`rounded-xl p-4 text-sm ${
                  turn.role === "user"
                    ? "ml-auto max-w-2xl bg-[#14452f] text-white"
                    : "border border-[#d5dfd7] bg-[#fafbf9] text-[#13221a]"
                }`}
              >
                <p className="whitespace-pre-line">{turn.text}</p>
                {turn.meta && (
                  <div className="mt-3 space-y-2 border-t border-[#e4ebe5] pt-3 text-xs">
                    {turn.meta.action_items.length > 0 && (
                      <ul className="list-disc space-y-1 pl-4 text-[#14452f]">
                        {turn.meta.action_items.map((item, i) => (
                          <li key={i}>{item}</li>
                        ))}
                      </ul>
                    )}
                    <div className="flex flex-wrap items-center gap-2 text-[11px] text-[#43574c]">
                      <span className="rounded bg-[#edf1ec] px-2 py-0.5 font-semibold text-[#14452f]">
                        Intelligence Mode: {turn.meta.intelligence_mode}
                      </span>
                      {turn.meta.safety_override_applied && (
                        <span className="inline-flex items-center gap-1 rounded bg-amber-100 px-2 py-0.5 font-semibold text-amber-950">
                          <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                          Safety Rule Applied
                        </span>
                      )}
                      <span>{turn.meta.data_freshness}</span>
                    </div>
                    <p className="text-[11px] text-[#43574c]">{turn.meta.disclaimer}</p>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            submitQuestion(input);
          }}
          className="flex flex-col gap-2 border-t border-[#edf1ec] pt-4 sm:flex-row"
        >
          <label htmlFor="assistant-input" className="sr-only">
            Ask a clean-air question
          </label>
          <input
            id="assistant-input"
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about morning walks, indoor air, windows, or commute CO2..."
            className="flex-1 rounded-xl border border-[#d5dfd7] bg-[#f6f7f4] px-4 py-2.5 text-sm text-[#13221a] focus:bg-white"
          />
          <button
            type="submit"
            disabled={askMutation.isPending}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#14452f] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#1c5a3e] disabled:opacity-60"
          >
            <Send className="h-4 w-4" aria-hidden="true" />
            {askMutation.isPending ? "Thinking..." : "Send"}
          </button>
        </form>
        {errorMsg && (
          <p className="text-xs font-semibold text-rose-800" role="alert">
            {errorMsg}
          </p>
        )}
      </section>
    </div>
  );
}
