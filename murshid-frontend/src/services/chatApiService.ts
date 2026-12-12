import { apiEndpoints } from "../config/api";
import type { AgentOption, Language } from "../types";

export async function sendChatMessage(params: {
  studentId: number;
  language: Language;
  message: string;
  agentChoice?: string;
}) {
  const response = await fetch(apiEndpoints.chat, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify({
      student_id: params.studentId,
      language: params.language,
      message: params.message,
      ...(params.agentChoice ? { agent_choice: params.agentChoice } : {}),
    }),
  });

  if (!response.ok) {
    throw new Error("Backend request failed");
  }

  const result = await response.json();

  const replyText =
    result?.data?.reply_text ||
    result?.reply_text ||
    "لم أتمكن من جلب الرد الآن.";

  const options: AgentOption[] = (result?.data?.options || []).map(
    (o: { agent_choice: string; label: string }) => ({ agentChoice: o.agent_choice, label: o.label })
  );

  return {
    replyText,
    options,
    agent: result?.data?.agent || "",
    intent: result?.data?.intent || "",
    raw: result,
  };
}