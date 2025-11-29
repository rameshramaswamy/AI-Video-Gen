import { useEffect, useState } from "react";

type ProjectEvent = {
  event: string;
  data: any;
};

export function useProjectStream(projectId: string | null) {
  const [messages, setMessages] = useState<ProjectEvent[]>([]);
  const [status, setStatus] = useState("IDLE");

  useEffect(() => {
    if (!projectId) return;

    const eventSource = new EventSource(
      `http://localhost:8000/api/v2/projects/${projectId}/stream`
    );

    eventSource.onmessage = (event) => {
      const parsed = JSON.parse(event.data);
      console.log("Received:", parsed);

      // Accumulate events
      setMessages((prev) => [...prev, parsed]);

      // Update High-level status
      if (parsed.event === "STATUS") {
        setStatus(parsed.data.step);
      }
    };

    eventSource.onerror = (err) => {
      console.error("SSE Error:", err);
      eventSource.close();
    };

    return () => {
      eventSource.close();
    };
  }, [projectId]);

  return { messages, status };
}
